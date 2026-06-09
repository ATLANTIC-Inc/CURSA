import { ComponentProps, FormEvent, useContext, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { AuthContext } from "../App";
import { cn } from "../lib/utils";
import GameIconsAxolotl from "./icons/GameIconsAxolotl";
import { Button } from "./ui/button";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "./ui/field";
import { Input } from "./ui/input";

interface LoginFormProps extends ComponentProps<"div"> {}

interface AuthContextType {
 login: (email: string, password: string) => Promise<void>;
}

export function LoginForm({ className, ...props }: LoginFormProps) {
 const navigate = useNavigate();
 const { login } = useContext(AuthContext) as AuthContextType;

 const [email, setEmail] = useState("");
 const [password, setPassword] = useState("");
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState("");

 const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  setError("");

  if (!email.trim() || !password.trim()) {
   setError("Введите email и пароль.");
   return;
  }

  setLoading(true);

  try {
   await login(email, password);
   navigate("/dashboard");
  } catch (submitError: unknown) {
   setError(submitError instanceof Error ? submitError.message : "Не удалось выполнить вход.");
  } finally {
   setLoading(false);
  }
 };

 return (
  <div className={cn("flex flex-col gap-6", className)} {...props}>
   <form onSubmit={handleSubmit}>
    <FieldGroup>
     <div className="flex flex-col items-center gap-2 text-center">
      <Link to="/login" className="flex flex-col items-center gap-2 font-medium">
             <div className="flex size-16 items-center justify-center rounded-md">
                <GameIconsAxolotl className="size-12" />
       </div>
       <span className="sr-only">Cursa</span>
      </Link>
      <h1 className="text-xl font-semibold">С возвращением в Cursa</h1>
      <FieldDescription>Введите email ниже, чтобы войти в аккаунт</FieldDescription>
     </div>
     <Field>
      <FieldLabel htmlFor="email">Email</FieldLabel>
      <Input
       id="email"
       type="email"
       placeholder="m@example.com"
       required
       value={email}
       onChange={(event) => setEmail(event.target.value)}
      />
     </Field>
     <Field>
      <div className="flex items-center">
       <FieldLabel htmlFor="password">Пароль</FieldLabel>
       <a
        href="/forgot-password"
        className="ml-auto text-sm underline-offset-4 hover:underline"
       >
        Забыли пароль?
       </a>
      </div>
      <Input
       id="password"
       type="password"
       required
       value={password}
       onChange={(event) => setPassword(event.target.value)}
      />
     </Field>
     {error ? <p className="text-sm text-destructive">{error}</p> : null}
     <Field>
      <Button type="submit" disabled={loading}>
       {loading ? "Входим..." : "Войти"}
      </Button>
     </Field>
    </FieldGroup>
   </form>
   <FieldDescription className="px-6 text-center">
    Нет аккаунта? <Link to="/register">Создать</Link>
   </FieldDescription>
  </div>
 );
}
