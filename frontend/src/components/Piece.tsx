/**
 * The object of a file, in the colours of the theme, and in layers where it is small (see
 * `.piece`), up to the height reached: what is left to print is its shape.
 */
export function Piece({
  cut,
  above = 0,
  alt = "",
}: {
  /** The object alone: see `lookAt`. */
  cut: string;
  /** Down to where it is not printed, as a share of the picture. */
  above?: number;
  alt?: string;
}) {
  const shape = { maskImage: `url(${cut})`, WebkitMaskImage: `url(${cut})` };
  return (
    <span className="piece-box relative block aspect-square h-full max-w-full">
      <span className="piece-layers absolute inset-0">
        {above > 0 && <span className="piece piece-left" style={shape} />}
        <span
          className="absolute inset-0 isolate"
          data-reached={above.toFixed(3)}
          style={
            above > 0
              ? { clipPath: `inset(${(above * 100).toFixed(1)}% 0 0 0)` }
              : undefined
          }
        >
          <img src={cut} alt={alt} className="h-full w-full object-contain" />
          <span className="piece" style={shape} />
        </span>
      </span>
    </span>
  );
}
