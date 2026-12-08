import { createRoot } from "react-dom/client";
import App from "./App";
import { SessionProvider } from "./state/SessionContext";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <SessionProvider>
    <App />
  </SessionProvider>,
);
