/** A drawing served with the page, in the colours of the theme (see `.piece`),
 * up to the height reached. */
export function DrawnShape({
  file,
  done,
}: {
  /** Its name, without what it ends with. */
  file: string;
  /** From 0 to 1. */
  done: number;
}) {
  const shape = {
    maskImage: `url(/${file}.svg)`,
    WebkitMaskImage: `url(/${file}.svg)`,
    mixBlendMode: "normal" as const,
  };
  return (
    <>
      {done < 1 && <span className="piece piece-left" style={shape} />}
      <span
        className="absolute inset-0"
        data-reached={done.toFixed(3)}
        style={
          done < 1
            ? { clipPath: `inset(${((1 - done) * 100).toFixed(1)}% 0 0 0)` }
            : undefined
        }
      >
        <span className="piece" style={shape} />
      </span>
    </>
  );
}
