import { Routes, Route, Link, useLocation } from "react-router-dom";
import Lobby from "./pages/Lobby.jsx";
import GeraNomeArquivo from "./pages/GeraNomeArquivo.jsx";
import Placeholder from "./pages/Placeholder.jsx";

export default function App() {
  const location = useLocation();
  const naLobby = location.pathname === "/";

  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">SDA Lobby</Link>
        {!naLobby && <Link to="/" className="voltar">← Voltar</Link>}
      </header>

      <main className="conteudo">
        <Routes>
          <Route path="/" element={<Lobby />} />
          <Route path="/gera-nome-arquivo" element={<GeraNomeArquivo />} />
          <Route path="/valida-login" element={<Placeholder titulo="Valida Login" />} />
          <Route path="/validar-escrita" element={<Placeholder titulo="Validar Escrita" />} />
          <Route path="/tratar-base" element={<Placeholder titulo="Tratar Base" />} />
          <Route path="/baixar-doc-bizagi" element={<Placeholder titulo="Baixar Documento Bizagi" />} />
          <Route path="*" element={<Placeholder titulo="Página não encontrada" />} />
        </Routes>
      </main>
    </div>
  );
}
