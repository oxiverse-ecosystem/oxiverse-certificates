import Image from "next/image";

// Renders the Oxiverse wordmark (not the "OXIVERSE" text). The wordmark SVG
// ships with a millimetre viewBox, so we pin explicit px dimensions to ensure
// it renders reliably. In dark mode it flips from black to white via the
// `.oxi-wordmark` filter defined in globals.css.
export function Brand({
  height = 22,
  className = "",
}: {
  height?: number;
  className?: string;
}) {
  const width = Math.round((height * 152.66458) / 28.839582);
  return (
    <Image
      src="/wordmark.svg"
      alt="Oxiverse"
      width={width}
      height={height}
      className={`oxi-wordmark ${className}`}
      style={{ height, width: "auto" }}
      priority
      suppressHydrationWarning
    />
  );
}

// Compact logo glyph (the circular mark) for tight spots like the sidebar.
export function BrandMark({ size = 28 }: { size?: number }) {
  return (
    <Image
      src="/oxiverse-logo.svg"
      alt="Oxiverse"
      width={size}
      height={size}
      className="rounded-full"
    />
  );
}
