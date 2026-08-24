import * as React from "react";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {}

const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type, ...props }, ref) => {
    return (
      <input
        type={type}
        ref={ref}
        className={`flex h-10 w-full rounded-md border px-3 py-2 text-sm outline-none transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${className || ""}`}
        style={{
          borderColor: "var(--oxi-outline-variant)",
          backgroundColor: "var(--oxi-surface-raised)",
          color: "var(--oxi-on-surface)",
        }}
        {...props}
      />
    );
  }
);
Input.displayName = "Input";

export { Input };
