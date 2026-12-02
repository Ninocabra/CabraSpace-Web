# Proxy CORS para Astrometry.net — Vercel

Proxy que permite al PI Workflow Web (servido estático en GitHub Pages) hablar con la API de
**Astrometry.net** sin que el navegador bloquee las peticiones por CORS.

- Función: [api/[...path].js](api/[...path].js) (Vercel **Edge Function**, catch-all de `/api/*`).
- CORS restringido a `https://ninocabra.github.io` y `localhost`.
- Inyección **opcional** de la API key vía variable de entorno (oculta la key del cliente).
- Lógica equivalente al worker de Cloudflare; test local: `node scratch/test_vercel_proxy.mjs` (4/4).

## 🚀 Despliegue (Vercel CLI — sin tocar la web de Vercel)

Desde **este** directorio (`vercel-proxy/`):

```bash
cd vercel-proxy
npx vercel login        # abre el navegador para autenticarte (una vez)
npx vercel --prod       # primer deploy: te hará unas preguntas (ver abajo)
```

Respuestas en el primer `vercel --prod`:
- **Set up and deploy?** → `y`
- **Which scope?** → tu cuenta
- **Link to existing project?** → `N` (créalo nuevo)
- **Project name?** → `astrometry-proxy`  *(así el dominio queda `astrometry-proxy.vercel.app`)*
- **In which directory is your code?** → `./`
- **Modify settings?** → `N`

Al terminar imprime la **Production URL** (p. ej. `https://astrometry-proxy.vercel.app`).

## 🔐 (Opcional) Ocultar tu API key

Para que la key no viaje en el JS público, fíjala como variable de entorno del proyecto y quítala del
cliente:

```bash
npx vercel env add ASTROMETRY_API_KEY production
# pega tu key cuando lo pida; luego redeploy:
npx vercel --prod
```

(Si la fijas aquí, en `pi-workflow.js` puedes mandar una key vacía/placeholder: el proxy la sobrescribe.)

## 🔗 Vincular con el proyecto

En [pi-workflow.js](../pi-workflow.js), sección Plate Solving:

```javascript
// CF-WORKER-BEGIN
let ASTROMETRY_PROXY_URL = "https://astrometry-proxy.vercel.app";  // <- tu Production URL
// CF-WORKER-END
```

Guarda, commitea y publica. El plate solve en producción usará el proxy.

## 🛡️ Protección contra abuso de coste (auditoría A5/A7, 02-12-2026)

Lo que ya hace el código (`api/model.js`, `api/proxy.js`):
- `Origin` ajeno (no cabraspace.com, www, ninocabra.github.io, localhost/127.0.0.1) -> **403**. Sin `Origin`
  (curl, navegación directa) se sirve igual, sin `Access-Control-Allow-Origin`. El `Origin` es falsificable
  fuera de un navegador: esto frena el hotlinking desde otras webs, **no** a un script malicioso.
- Solo GET/HEAD/OPTIONS (modelos) y GET/POST/OPTIONS (Astrometry); el resto -> **405**.
- Cuerpo > 10 MB -> **413** (la plataforma Edge ya corta en 4,5 MB con `FUNCTION_PAYLOAD_TOO_LARGE`).
- Modelos: `Cache-Control: ... immutable` solo si GitHub responde 2xx; en error, `no-store`.
- Limitación conocida: el CDN de Vercel solo cachea respuestas de funciones de **hasta 10 MB**, así que los
  modelos de ~200 MB **no** se cachean en el CDN pese a `s-maxage`: cada descarga completa sigue yendo a GitHub
  (y consume ancho de banda de la función). Solo cachea el navegador del visitante. Los modelos pequeños sí.

**Rate limiting real (hay que activarlo en el panel, no está en el código).** WAF Rate Limiting está en todos los
planes (Hobby: 1 regla por proyecto; ventana 10 s – 10 min; claves IP / JA4). Doc:
https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting

1. Panel de Vercel -> proyecto `astronomy-proxy` -> **Firewall** -> **Configure** -> **+ New Rule**.
2. Nombre p. ej. `rl-proxy`. En **If**: *Request Path* **Starts with** `/m/` (modelos). Con plan Hobby solo cabe
   **una** regla: usa *OR* con un segundo grupo *Request Path* **Starts with** `/api/` para cubrir ambos.
   (Las rutas `/m/*` y `/api/*` se evalúan con la URL pública, antes de los rewrites de `vercel.json`.)
3. **Then**: *Rate Limit*, algoritmo *Fixed Window*, ventana 60 s, límite orientativo 20 peticiones por IP
   (un visitante legítimo baja 1-3 modelos por sesión; Astrometry hace unas decenas de sondeos de estado
   al resolver: si se queda corto, sube a 60). Clave: *IP*. Acción: *Too Many Requests (429)*.
4. Empieza con acción **Log** unos días para ver el efecto, luego cámbiala a 429.
5. **Save Rule** -> **Review Changes** -> **Publish**.
6. Comprobar en Firewall > Overview que la regla cuenta tráfico. Los contadores son por región.
