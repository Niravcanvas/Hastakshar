import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";

export type ButtonVariant = "primary" | "secondary";

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-neutral-ink text-neutral-canvas border border-neutral-ink hover:bg-neutral-body disabled:opacity-50",
  secondary:
    "bg-neutral-canvas text-neutral-ink border border-neutral-line-strong hover:border-neutral-ink hover:bg-neutral-surface disabled:opacity-50",
};

const BASE_CLASSES =
  "inline-flex items-center justify-center gap-2 min-h-[48px] px-5 py-3 rounded text-base font-medium transition-colors duration-150 disabled:cursor-not-allowed";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  fullWidth?: boolean;
  children: ReactNode;
}

export function Button({
  variant = "primary",
  fullWidth = false,
  type = "button",
  className,
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      {...rest}
      className={cn(BASE_CLASSES, VARIANT_CLASSES[variant], fullWidth && "w-full", className)}
    >
      {children}
    </button>
  );
}

export interface LinkButtonProps extends Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> {
  href: string;
  variant?: ButtonVariant;
  fullWidth?: boolean;
  /** Load a new document, for pages that need their own response headers. */
  fullLoad?: boolean;
  children: ReactNode;
}

export function LinkButton({
  href,
  variant = "primary",
  fullWidth = false,
  fullLoad = false,
  className,
  children,
  ...rest
}: LinkButtonProps) {
  const classes = cn(BASE_CLASSES, VARIANT_CLASSES[variant], fullWidth && "w-full", className);
  if (fullLoad) {
    return (
      <a href={href} {...rest} className={classes}>
        {children}
      </a>
    );
  }
  return (
    <Link href={href} {...rest} className={classes}>
      {children}
    </Link>
  );
}
