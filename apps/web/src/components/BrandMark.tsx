interface BrandMarkProps {
  monochrome?: boolean;
  size?: number;
  className?: string;
}

const THREAD_COLORS = ["#524CE3", "#9554D2", "#D24E91", "#E8B616", "#009A9A"] as const;

export function BrandMark({ monochrome = false, size = 24, className }: BrandMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      {THREAD_COLORS.map((color, idx) => (
        <rect
          key={color}
          x={2 + idx * 4.25}
          y={idx % 2 === 0 ? 3 : 5}
          width={2.5}
          height={idx % 2 === 0 ? 18 : 14}
          rx={1.25}
          fill={monochrome ? "currentColor" : color}
        />
      ))}
    </svg>
  );
}
