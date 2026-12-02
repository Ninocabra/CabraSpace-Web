// Proxy CORS para Astrometry.net — Vercel Edge Function (función única).
// El routing lo hace vercel.json con un rewrite /api/:path* -> /api/proxy?__upstreamPath=:path*
// (el catch-all dinámico [...path].js no captura rutas multi-segmento en runtime edge).
// El cliente (pi-workflow.js) reescribe SOLO el dominio nova.astrometry.net -> ASTROMETRY_PROXY_URL,
// conservando el path; aquí reconstruimos el upstream a partir de __upstreamPath.

export const config = { runtime: "edge" };

const UPSTREAM = "https://nova.astrometry.net";

// Devuelve el propio origin si esta permitido, null si llega un Origin ajeno.
// Sin cabecera Origin (curl, navegacion directa) -> "" (se sirve, sin ACAO).
function resolveAllowedOrigin(origin) {
  if (!origin) return "";
  const isLocalhost = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin);
  const isAllowedHost =
    origin === "https://ninocabra.github.io" ||
    origin === "https://cabraspace.com" ||
    origin === "https://www.cabraspace.com";
  return (isLocalhost || isAllowedHost) ? origin : null;
}

// El cliente sube un JPEG reducido (04-plate-solving.js). La plataforma Edge ya corta en 4.5 MB
// (FUNCTION_PAYLOAD_TOO_LARGE); este tope propio es defensa en profundidad si eso cambia.
const MAX_BODY_BYTES = 10 * 1024 * 1024;

function jsonError(status, body, allowedOrigin, extra) {
  const headers = new Headers({ "Content-Type": "application/json", "Cache-Control": "no-store", "Vary": "Origin" });
  if (allowedOrigin) headers.set("Access-Control-Allow-Origin", allowedOrigin);
  if (extra) for (const k of Object.keys(extra)) headers.set(k, extra[k]);
  return new Response(JSON.stringify(body), { status, headers });
}

export default async function handler(request) {
  const url = new URL(request.url);

  // Ruta upstream inyectada por el rewrite de vercel.json (p. ej. "submissions/123").
  const upstreamPath = url.searchParams.get("__upstreamPath") || "";
  // Resto de query params originales (sin el reservado) por si los hubiera.
  const passthrough = new URLSearchParams(url.search);
  passthrough.delete("__upstreamPath");
  const qs = passthrough.toString();
  const targetUrl = `${UPSTREAM}/api/${upstreamPath}` + (qs ? `?${qs}` : "");

  const origin = request.headers.get("Origin");
  const allowedOrigin = resolveAllowedOrigin(origin);

  // Origin presente y ajeno -> 403 (nada de ACAO:* para terceros: consumen cuota de Astrometry).
  if (allowedOrigin === null) {
    return jsonError(403, { status: "error", proxy_error: "origin not allowed" }, "");
  }

  // Solo GET / POST / OPTIONS (la API de Astrometry no necesita mas).
  if (request.method !== "GET" && request.method !== "POST" && request.method !== "OPTIONS") {
    return jsonError(405, { status: "error", proxy_error: "method not allowed" }, allowedOrigin,
      { Allow: "GET, POST, OPTIONS" });
  }

  // Preflight CORS
  if (request.method === "OPTIONS") {
    const h = {
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers":
        request.headers.get("Access-Control-Request-Headers") ||
        "Content-Type, Authorization, X-Requested-With",
      "Access-Control-Max-Age": "86400",
      "Vary": "Origin",
    };
    if (allowedOrigin) h["Access-Control-Allow-Origin"] = allowedOrigin;
    return new Response(null, { status: 204, headers: h });
  }

  // __upstreamPath no puede subir de directorio: se rechaza '..' tal cual y tras decodificar (una y dos
  // veces, por si llega doble codificado). Una codificacion malformada tambien es 400.
  let decodedPath;
  try {
    const d1 = decodeURIComponent(upstreamPath);
    decodedPath = [upstreamPath, d1, decodeURIComponent(d1)].join("|");
  } catch (e) {
    return jsonError(400, { status: "error", proxy_error: "invalid upstream path" }, allowedOrigin);
  }
  if (decodedPath.includes("..")) {
    return jsonError(400, { status: "error", proxy_error: "invalid upstream path" }, allowedOrigin);
  }

  // Tope de tamano: primero por Content-Length (barato), luego por el cuerpo real (puede ir chunked).
  // Si la cabecera existe pero no es un entero decimal valido -> 400 (Number("abc") = NaN no pasaria el tope).
  const rawLen = request.headers.get("content-length");
  if (rawLen !== null && !/^\d+$/.test(rawLen.trim())) {
    return jsonError(400, { status: "error", proxy_error: "invalid content-length" }, allowedOrigin);
  }
  const declaredLen = rawLen === null ? 0 : Number(rawLen.trim());
  if (declaredLen > MAX_BODY_BYTES) {
    return jsonError(413, { status: "error", proxy_error: "body too large" }, allowedOrigin);
  }

  // IMPORTANTE: NO copiamos las cabeceras del navegador. En el runtime Edge, reenviar el conjunto
  // completo del navegador (content-length desfasado tras re-bufferizar, host, origin, referer,
  // sec-fetch-*, client-hints, cookie...) puede tumbar la funcion -> 503 "Service Unavailable".
  // Astrometry solo necesita el Content-Type para parsear el multipart/urlencoded. Construimos un
  // set minimo y pedimos respuesta SIN comprimir (evita lios de content-encoding al re-emitir).
  try {
    let outBody = null;
    const outHeaders = new Headers();
    outHeaders.set("accept-encoding", "identity");
    const hasBody = request.method !== "GET" && request.method !== "HEAD";
    if (hasBody) {
      // Se lee el cuerpo una sola vez a un buffer para medirlo de verdad.
      const rawBuf = await request.arrayBuffer();
      if (rawBuf.byteLength > MAX_BODY_BYTES) {
        return jsonError(413, { status: "error", proxy_error: "body too large" }, allowedOrigin);
      }
      const contentType = request.headers.get("content-type") || "";
      const secretApiKey =
        (typeof process !== "undefined" && process.env) ? process.env.ASTROMETRY_API_KEY : undefined;
      const isLogin = upstreamPath === "login" && request.method === "POST";

      if (isLogin && secretApiKey && contentType.includes("application/x-www-form-urlencoded")) {
        // Hardening opcional: inyectar la API key desde el secreto del entorno.
        try {
          const text = new TextDecoder().decode(rawBuf);
          const params = new URLSearchParams(text);
          const reqJsonStr = params.get("request-json");
          if (reqJsonStr) {
            const reqJson = JSON.parse(reqJsonStr);
            reqJson.apikey = secretApiKey;
            params.set("request-json", JSON.stringify(reqJson));
            outBody = params.toString();
          } else {
            outBody = text;
          }
        } catch (e) {
          outBody = rawBuf;
        }
      } else {
        outBody = rawBuf;
      }
      // El Content-Type (con su boundary) es imprescindible para el multipart.
      if (contentType) outHeaders.set("content-type", contentType);
    }

    const response = await fetch(targetUrl, {
      method: request.method,
      headers: outHeaders,
      body: outBody,
      redirect: "follow",
    });

    const corsHeaders = new Headers();
    if (allowedOrigin) corsHeaders.set("Access-Control-Allow-Origin", allowedOrigin);
    corsHeaders.set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    corsHeaders.set("Access-Control-Allow-Headers", "Content-Type, Authorization");
    corsHeaders.set("Vary", "Origin");
    const upstreamCT = response.headers.get("content-type");
    if (upstreamCT) corsHeaders.set("content-type", upstreamCT);

    // Bufferizamos el cuerpo para no depender del streaming en Edge.
    const buf = await response.arrayBuffer();
    return new Response(buf, {
      status: response.status,
      statusText: response.statusText,
      headers: corsHeaders,
    });
  } catch (err) {
    // Nunca devolver un 503/HTML a secas: el cliente recibe JSON con CORS y el motivo.
    return jsonError(502, { status: "error", proxy_error: String((err && err.message) || err) }, allowedOrigin);
  }
}
