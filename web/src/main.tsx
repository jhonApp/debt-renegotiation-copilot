import { createRoot } from "react-dom/client";

// Foundation placeholder; the panels arrive in RF-11.
function App() {
  return (
    <main>
      <h1>Manager Workspace</h1>
      <p>Valores fictícios, não são ofertas.</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
