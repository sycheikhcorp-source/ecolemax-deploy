// Ping externe gratuit — réveille EcoleMax (Render) toutes les 5 minutes.
// Netlify Scheduled Function : tourne côté Netlify, donc indépendant de Render.
export default async () => {
  const cibles = ["https://ecolemax-flask-sycheikhcorp.koyeb.app/health"];
  const resultats = [];

  for (const url of cibles) {
    const debut = Date.now();
    try {
      const r = await fetch(url, {
        headers: { "User-Agent": "EcoleMax-KeepAlive/1.0" },
        redirect: "follow",
      });
      resultats.push({ url, http: r.status, ms: Date.now() - debut });
    } catch (e) {
      resultats.push({ url, erreur: String(e).slice(0, 200), ms: Date.now() - debut });
    }
  }

  console.log("keepalive", JSON.stringify(resultats));
  return new Response(JSON.stringify(resultats), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
};

// Toutes les 5 minutes (Render met en veille après 15 min d'inactivité)
export const config = { schedule: "*/5 * * * *" };
