import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { TOOLS } from "../tools.js";

export default function Lobby() {
  const [busca, setBusca] = useState("");
  const navigate = useNavigate();

  const filtrados = TOOLS.filter((t) =>
    t.nome.toLowerCase().includes(busca.trim().toLowerCase())
  );

  function abrir(t) {
    if (t.tipo === "externa" && t.href) {
      // App separado — redireciona pra ele (mesma aba).
      window.location.href = t.href;
    } else {
      navigate(`/${t.slug}`);
    }
  }

  return (
    <div className="lobby">
      <div className="lobby-head">
        <div>
          <h1>SDA Lobby</h1>
          <p className="sub">Suas ferramentas, num só lugar</p>
        </div>
      </div>

      <input
        className="busca"
        placeholder="Buscar..."
        value={busca}
        onChange={(e) => setBusca(e.target.value)}
      />

      <div className="grid">
        {filtrados.map((t) => (
          <button
            key={t.slug}
            className="card"
            onClick={() => abrir(t)}
            title={t.desc}
          >
            <span className="badge">{t.sigla}</span>
            <span className="card-nome">{t.nome}</span>
            {t.status === "stub" && <span className="tag-stub">em breve</span>}
            {t.tipo === "externa" && <span className="tag-ext">↗</span>}
          </button>
        ))}
        {filtrados.length === 0 && (
          <p className="vazio">Nenhuma ferramenta corresponde à busca.</p>
        )}
      </div>
    </div>
  );
}
