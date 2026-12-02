// Proxy CORS para modelos ONNX — Vercel Edge Function.
// GitHub Releases (Azure Blob) NO devuelve `Access-Control-Allow-Origin`, así que el navegador
// bloquea el fetch cross-origin desde cabraspace.com ("Failed to fetch"). Este endpoint descarga
// el modelo server-side (siguiendo el redirect 302 -> Azure) y lo re-emite con CORS, en streaming.
//
// Routing: vercel.json reescribe /m/:file -> /api/model?file=:file
// El cliente pide https://<proxy>/m/<archivo.onnx>; aquí solo servimos archivos de NUESTRA Release
// (allowlist por nombre) para no abrir un proxy genérico (anti-SSRF).

export const config = { runtime: "edge" };

const RELEASE_BASE =
  "https://github.com/Ninocabra/CabraSpace-Web/releases/download/models-v1/";

// Solo nombres tipo "algo.onnx": sin barras (el charset no las admite) y sin '..' (lookahead negativo),
// lo que impide path traversal y SSRF.
const SAFE_NAME = /^(?!.*\.\.)[A-Za-z0-9._-]+\.onnx$/;

// Lista de origenes permitidos. Devuelve el propio origin si esta permitido, null si llega un
// Origin ajeno. Sin cabecera Origin (navegacion directa, curl) -> "" (se sirve, sin ACAO).
function resolveAllowedOrigin(origin) {
  if (!origin) return "";
  const isLocalhost = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin);
  const isAllowedHost =
    origin === "https://ninocabra.github.io" ||
    origin === "https://cabraspace.com" ||
    origin === "https://www.cabraspace.com";
  return (isLocalhost || isAllowedHost) ? origin : null;
}

function jsonError(status, body, allowedOrigin, extra) {
  const headers = new Headers({ "Content-Type": "application/json", "Cache-Control": "no-store", "Vary": "Origin" });
  if (allowedOrigin) headers.set("Access-Control-Allow-Origin", allowedOrigin);
  if (extra) for (const k of Object.keys(extra)) headers.set(k, extra[k]);
  return new Response(JSON.stringify(body), { status, headers });
}

export default async function handler(request) {
  const url = new URL(request.url);
  const file = url.searchParams.get("file") || "";
  const origin = request.headers.get("Origin");
  const allowedOrigin = resolveAllowedOrigin(origin);

  // Origin presente y ajeno -> 403 (no servimos con ACAO:* a sitios de terceros: coste de ancho de banda).
  if (allowedOrigin === null) {
    return jsonError(403, { error: "origin not allowed" }, "");
  }

  if (request.method !== "GET" && request.method !== "HEAD" && request.method !== "OPTIONS") {
    return jsonError(405, { error: "method not allowed" }, allowedOrigin, { Allow: "GET, HEAD, OPTIONS" });
  }

  if (request.method === "OPTIONS") {
    const h = {
      "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
      "Access-Control-Allow-Headers": "Range, Content-Type",
      "Access-Control-Max-Age": "86400",
      "Vary": "Origin",
    };
    if (allowedOrigin) h["Access-Control-Allow-Origin"] = allowedOrigin;
    return new Response(null, { status: 204, headers: h });
  }

  if (!SAFE_NAME.test(file)) {
    return jsonError(400, { error: "invalid model name" }, allowedOrigin);
  }

  const targetUrl = RELEASE_BASE + file;

  // IMPORTANTE: NO reenviamos Range ni devolvemos 206. El cliente (fetchModelWithCache) siempre
  // descarga el modelo entero; servir respuestas parciales permitiría que el CDN de Vercel cachee
  // un trozo (p.ej. 1 byte) y lo sirva a todos -> "protobuf parsing failed". Siempre GET completo -> 200.
  try {
    const upstream = await fetch(targetUrl, {
      method: request.method === "HEAD" ? "HEAD" : "GET",
      redirect: "follow",
    });

    const headers = new Headers();
    if (allowedOrigin) headers.set("Access-Control-Allow-Origin", allowedOrigin);
    headers.set("Access-Control-Expose-Headers", "Content-Length, ETag");
    headers.set("Vary", "Origin");
    headers.set("Content-Type", "application/octet-stream");
    // Solo cacheamos (navegador un anio + CDN de Vercel via s-maxage) si el upstream respondio OK.
    // Un 404/403/429 transitorio de GitHub no debe quedar fijado un anio en el navegador del visitante.
    // Nota: el CDN de Vercel solo cachea respuestas <= 10 MB; los modelos grandes (~200 MB) siguen
    // yendo a GitHub en cada descarga (ver README).
    headers.set(
      "Cache-Control",
      upstream.ok
        ? "public, max-age=31536000, s-maxage=31536000, immutable"
        : "no-store"
    );
    for (const h of ["content-length", "etag"]) {
      const v = upstream.headers.get(h);
      if (v) headers.set(h, v);
    }

    // Streaming directo (no bufferiza los ~200MB en memoria de la función).
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers,
    });
  } catch (err) {
    return jsonError(502, { error: err.message }, allowedOrigin);
  }
}
