import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[var(--ring)] focus:ring-offset-2",
  {
    variants: {
      variant: {
        default: "border-transparent bg-[var(--primary)] text-[var(--on-primary)]",
        secondary: "border-transparent bg-[var(--surface-container-high)] text-[var(--on-surface-variant)]",
        destructive: "border-transparent bg-[var(--error-container)] text-[var(--error)]",
        outline: "text-[var(--on-surface)]",
        critical: "bg-[var(--error-container)] text-[var(--error)] border-[#f7b6b2]",
        high: "bg-[#fff4db] text-[var(--ksp-amber)] border-[#efd49c]",
        medium: "bg-[#eef5ff] text-[var(--primary)] border-[#bfd0ee]",
        low: "bg-[#e8f5ee] text-[var(--ksp-green)] border-[#b9ddc9]",
        info: "bg-[#e8f7f8] text-[var(--ksp-cyan)] border-[#b8dfe3]",
        ai: "bg-[#f0edff] text-[var(--ksp-violet)] border-[#cfc7ff]",
        live: "bg-[var(--error-container)] text-[var(--error)] border-[#f7b6b2]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
