import { useState } from "react";
import { layoutPorCodigo } from "../data/layouts.js";

function agora() {
  const d = new Date();
  const p = (n, l = 2) => String(n).padStart(l, "0");
  return (
    `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}` +
    `${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`
  );
}

export default function GeraNomeArquivo() {
  const [codigo, setCodigo] = useState("");
  const [ident, setIdent] = useState("");
  const [subprograma, setSubprograma] = useState("");
  const [quant, setQuant] = useState("");
  const [resultado, setResultado] = useState("");
  const [erro, setErro] = useState("");
  const [copiado, setCopiado] = useState(false);

  function gerar(e) {
    e.preventDefault();
    setErro("");
    setCopiado(false);
    const layout = layoutPorCodigo(codigo.trim());
    if (!layout) {
      setResultado("");
      setErro(`Layout desconhecido para o código "${codigo}".`);
      return;
    }
    const contador = quant.trim().padStart(9, "0");
    const nome = `ARQ_${layout}_${codigo.trim()}_${ident.trim().toUpperCase()}_${subprograma.trim()}_${agora()}_${contador}.csv`;
    setResultado(nome);
  }

  async function copiar() {
    try {
      await navigator.clipboard.writeText(resultado);
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1500);
    } catch {
      setErro("Não foi possível copiar.");
    }
  }

  return (
    <div className="tool">
      <h2>Gera Nome de Arquivo</h2>
      <form className="form" onSubmit={gerar}>
        <label>
          Código de Layout
          <input value={codigo} onChange={(e) => setCodigo(e.target.value)} placeholder="ex: 185" />
        </label>
        <label>
          Identificador (I/E/U/A)
          <input value={ident} onChange={(e) => setIdent(e.target.value)} placeholder="ex: I" />
        </label>
        <label>
          Subprograma
          <input value={subprograma} onChange={(e) => setSubprograma(e.target.value)} placeholder="ex: 1212" />
        </label>
        <label>
          Quantitativo
          <input value={quant} onChange={(e) => setQuant(e.target.value)} placeholder="ex: 100" />
        </label>
        <button type="submit" className="btn-primario">Gerar nome</button>
      </form>

      {erro && <p className="erro">{erro}</p>}

      {resultado && (
        <div className="resultado">
          <code>{resultado}</code>
          <button onClick={copiar} className="btn-secundario">
            {copiado ? "Copiado!" : "Copiar"}
          </button>
        </div>
      )}
    </div>
  );
}
