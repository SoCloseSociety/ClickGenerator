import { engineGet, type Client } from "@/lib/engine";

// Page serveur : liste les clients depuis l'API engine (preuve d'intégration).
export default async function Home() {
  let clients: Client[] = [];
  let error: string | null = null;
  try {
    clients = await engineGet<Client[]>("/clients");
  } catch (e) {
    error = (e as Error).message;
  }

  return (
    <main style={{ maxWidth: 900, margin: "0 auto", padding: 32 }}>
      <h1>⚡ ClickGenerator — Dashboard multi-tenant (scaffold)</h1>
      <p style={{ opacity: 0.7 }}>
        Front Next.js consommant l&apos;API du moteur via <code>/api/engine</code>.
        Le dashboard opérationnel complet est déjà servi par le moteur sur son port.
      </p>
      <h2>Clients</h2>
      {error ? (
        <p style={{ color: "#ff7a42" }}>
          Moteur injoignable ({error}). Lancez l&apos;engine puis définissez{" "}
          <code>ENGINE_URL</code>.
        </p>
      ) : clients.length === 0 ? (
        <p style={{ opacity: 0.6 }}>Aucun client (ajoutez-en via l&apos;API /clients).</p>
      ) : (
        <ul>
          {clients.map((c) => (
            <li key={c.id}>
              {c.name} <span style={{ opacity: 0.5 }}>({c.slug})</span>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
