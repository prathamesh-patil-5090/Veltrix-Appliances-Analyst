type BrandLogoProps = {
  size?: number
  className?: string
  /** Decorative by default; set alt when the logo is the sole brand label. */
  alt?: string
}

/** Shared Veltrix mark — SVG in /public for crisp favicon + UI use. */
export function BrandLogo({
  size = 36,
  className = '',
  alt = '',
}: BrandLogoProps) {
  return (
    <img
      src="/logo.svg"
      width={size}
      height={size}
      alt={alt}
      className={`shrink-0 rounded-[22%] ${className}`}
      draggable={false}
    />
  )
}
