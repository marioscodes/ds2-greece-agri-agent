import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const buttonVariants = cva(
  "inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl border px-4 font-semibold transition-colors disabled:cursor-default disabled:opacity-65 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-pine",
  { variants: { variant: {
    primary: "border-pine bg-pine text-white hover:bg-pine-hover",
    outline: "border-line bg-white text-ink hover:bg-sage-pale",
    quiet: "border-transparent text-pine hover:bg-sage-pale",
  } }, defaultVariants: { variant: "primary" } },
);

export function Button({ className, variant, type = "button", ...props }: ComponentProps<"button"> & VariantProps<typeof buttonVariants>) {
  return <button type={type} className={cn(buttonVariants({ variant }), className)} {...props} />;
}

export function Card({ className, ...props }: ComponentProps<"section">) {
  return <section className={cn("rounded-[20px] border border-line bg-white", className)} {...props} />;
}

const badgeVariants = cva("inline-flex min-h-7 w-fit items-center gap-1.5 rounded-full px-2.5 text-xs font-bold", {
  variants: { variant: {
    green: "bg-sage text-pine",
    amber: "bg-amber-soft text-amber-ink",
    slate: "bg-slate-soft text-slate-ink",
  } },
  defaultVariants: { variant: "green" },
});

export function Badge({ className, variant, ...props }: ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
