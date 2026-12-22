import * as React from "react";
import * as SeparatorPrimitive from "@radix-ui/react-separator";
import { cn } from "@/lib/utils";

export function Alert({
  className,
  variant = "info",
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { variant?: "info" | "warning" | "error" | "success" }) {
  const styles = {
    info: "border-indigo-200 bg-indigo-50/70 text-slate-800",
    warning: "border-amber-200 bg-amber-50/80 text-amber-950",
    error: "border-red-200 bg-red-50/80 text-red-900",
    success: "border-emerald-200 bg-emerald-50/80 text-emerald-900",
  };
  return (
    <div
      role="alert"
      className={cn("rounded-lg border p-4 text-sm", styles[variant], className)}
      {...props}
    />
  );
}

export function Separator({
  className,
  orientation = "horizontal",
  decorative = true,
  ...props
}: React.ComponentPropsWithoutRef<typeof SeparatorPrimitive.Root>) {
  return (
    <SeparatorPrimitive.Root
      decorative={decorative}
      orientation={orientation}
      className={cn(
        "shrink-0 bg-border",
        orientation === "horizontal" ? "h-[1px] w-full" : "h-full w-[1px]",
        className,
      )}
      {...props}
    />
  );
}

export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("animate-pulse rounded-md bg-muted", className)} {...props} />;
}
