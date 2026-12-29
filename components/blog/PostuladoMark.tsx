interface PostuladoMarkProps {
  /** Nos menus: "blog" em letra pequena, embaixo do nome. */
  withLegend?: boolean;
}

/** Nome do blog em dois blocos, "Post" e "ulado", encaixados como as peças do logo. */
export default function PostuladoMark({
  withLegend = false,
}: PostuladoMarkProps) {
  return (
    <>
      <span className="sr-only">
        {withLegend ? "Postulado, o blog do Axioma" : "Postulado"}
      </span>
      <span aria-hidden="true" className="postulado">
        <span className="postulado-post">Post</span>
        <span className="postulado-ulado">ulado</span>
        {withLegend && <span className="postulado-legenda">blog</span>}
      </span>
    </>
  );
}
