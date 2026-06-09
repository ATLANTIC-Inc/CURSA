import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";

import { cn } from "../../lib/utils";

const buttonVariants = cva(
 "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[6px] text-[16px] font-normal leading-6 text-foreground ring-offset-background transition-all duration-200 ease-out focus-visible:outline-none focus-visible:ring-0 focus-visible:shadow-focus active:translate-y-[1px] disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
 {
  variants: {
   variant: {
    default:
     "bg-primary text-primary-foreground shadow-inset-button hover:opacity-80 active:opacity-80",
    destructive: "bg-destructive text-destructive-foreground hover:bg-destructive/90",
    outline:
     "border border-[rgba(28,28,28,0.4)] bg-transparent text-foreground hover:opacity-80 active:opacity-80",
    secondary: "bg-secondary text-secondary-foreground hover:opacity-80 active:opacity-80",
    ghost: "bg-[rgba(28,28,28,0.04)] hover:bg-[rgba(28,28,28,0.03)]",
    link: "text-foreground underline underline-offset-4 hover:opacity-80",
   },
   size: {
    default: "h-auto px-4 py-2",
    sm: "h-auto px-3 py-1.5 text-[14px]",
    lg: "h-auto px-6 py-2.5",
    icon: "h-9 w-9 rounded-full",
   },
  },
  defaultVariants: {
   variant: "default",
   size: "default",
  },
 },
);

export interface ButtonProps
 extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
 asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
 ({ className, variant, size, asChild = false, ...props }, ref) => {
  const Comp = asChild ? Slot : "button";
  return (
   <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />
  );
 },
);
Button.displayName = "Button";

export { Button, buttonVariants };

