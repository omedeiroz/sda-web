export default function Placeholder({ titulo }) {
  return (
    <div className="tool">
      <h2>{titulo}</h2>
      <p className="sub">
        Esta ferramenta ainda será portada para a web. A estrutura (frontend + backend)
        já está pronta — falta implementar a tela e ligar no endpoint do backend.
      </p>
    </div>
  );
}
