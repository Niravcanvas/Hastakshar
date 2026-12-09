import Image from "next/image";
import { cn } from "@/lib/utils";

export type StateArtName = "sitting" | "clumsy" | "unboxing" | "plant";

export interface StateArtProps {
  name: StateArtName;
  className?: string;
}

export function StateArt({ name, className }: StateArtProps) {
  return (
    <Image
      src={`/illustrations/${name}.svg`}
      alt=""
      aria-hidden="true"
      width={240}
      height={180}
      loading="lazy"
      unoptimized
      className={cn("mx-auto block w-full max-w-[240px] h-auto select-none", className)}
    />
  );
}
