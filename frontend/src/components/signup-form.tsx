import { ComponentProps, FormEvent, useContext, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { AuthContext } from "../App";
import { authApi } from "../api/client";
import { cn } from "../lib/utils";
import GameIconsAxolotl from "./icons/GameIconsAxolotl";
import { Button } from "./ui/button";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from "./ui/dialog";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "./ui/field";
import { Input } from "./ui/input";

interface SignupFormProps extends ComponentProps<"div"> {}

interface SignupCompletionData {
 firstName: string;
 lastName: string;
 organization: string;
 password: string;
 confirmPassword: string;
}

interface AuthContextType {
 login: (email: string, password: string) => Promise<void>;
}

const initialCompletionData: SignupCompletionData = {
 firstName: "",
 lastName: "",
 organization: "",
 password: "",
 confirmPassword: "",
};

export function SignupForm({ className, ...props }: SignupFormProps) {
 const navigate = useNavigate();
 const { login } = useContext(AuthContext) as AuthContextType;

 const [email, setEmail] = useState("");
 const [completionData, setCompletionData] = useState<SignupCompletionData>(initialCompletionData);
 const [dialogOpen, setDialogOpen] = useState(false);
 const [loading, setLoading] = useState(false);
 const [error, setError] = useState("");

 const canSubmitCompletion = useMemo(
  () =>
   completionData.firstName.trim().length > 0 &&
   completionData.password.length >= 8 &&
   completionData.password === completionData.confirmPassword,
  [completionData],
 );

 const handleEmailSubmit = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  if (!email.trim()) {
   return;
  }
  setError("");
  setDialogOpen(true);
 };

 const handleCompletionSubmit = async (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();

  if (!canSubmitCompletion) {
   setError("Заполните обязательные поля и проверьте пароль.");
   return;
  }

  setLoading(true);
  setError("");

  try {
   await authApi.register({
    email,
    password: completionData.password,
    first_name: completionData.firstName,
    last_name: completionData.lastName,
    organization: completionData.organization,
   });
   await login(email, completionData.password);
   navigate("/dashboard");
  } catch (submitError: unknown) {
   setError(
    submitError instanceof Error ? submitError.message : "Не удалось завершить регистрацию.",
   );
  } finally {
   setLoading(false);
  }
 };

 const handleCompletionChange = (field: keyof SignupCompletionData, value: string) => {
  setCompletionData((previous) => ({ ...previous, [field]: value }));
 };

 return (
  <>
   <div className={cn("flex flex-col gap-6", className)} {...props}>
    <form onSubmit={handleEmailSubmit}>
     <FieldGroup>
      <div className="flex flex-col items-center gap-2 text-center">
       <Link to="/register" className="flex flex-col items-center gap-2 font-medium">
                <div className="flex size-16 items-center justify-center rounded-md">
                 <GameIconsAxolotl className="size-12" />
        </div>
        <span className="sr-only">Cursa</span>
       </Link>
       <h1 className="text-xl font-semibold">Добро пожаловать в Cursa</h1>
       <FieldDescription>
        Уже есть аккаунт? <Link to="/login">Войти</Link>
       </FieldDescription>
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
       <Button type="submit">Создать аккаунт</Button>
      </Field>
     </FieldGroup>
    </form>
    <FieldDescription className="px-6 text-center">
     Нажимая «Создать аккаунт», вы принимаете{" "}
     <Link to="/terms" className="underline underline-offset-4 hover:text-primary">
      пользовательское соглашение
     </Link>
     ,{" "}
     <Link to="/privacy" className="underline underline-offset-4 hover:text-primary">
      политику конфиденциальности
     </Link>{" "}
     и{" "}
     <Link to="/cookies" className="underline underline-offset-4 hover:text-primary">
      политику cookies
     </Link>
     .
    </FieldDescription>
   </div>

   <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
    <DialogContent>
     <DialogHeader>
      <DialogTitle>Завершите создание аккаунта</DialogTitle>
      <DialogDescription>
       Заполните оставшиеся поля, чтобы создать аккаунт Cursa для {email || "вашего email"}.
      </DialogDescription>
     </DialogHeader>

     <form onSubmit={handleCompletionSubmit} className="grid gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
       <Field>
        <FieldLabel htmlFor="first-name">Имя</FieldLabel>
        <Input
         id="first-name"
         value={completionData.firstName}
         onChange={(event) => handleCompletionChange("firstName", event.target.value)}
         required
        />
       </Field>
       <Field>
        <FieldLabel htmlFor="last-name">Фамилия</FieldLabel>
        <Input
         id="last-name"
         value={completionData.lastName}
         onChange={(event) => handleCompletionChange("lastName", event.target.value)}
        />
       </Field>
      </div>

      <Field>
       <FieldLabel htmlFor="organization">Организация</FieldLabel>
       <Input
        id="organization"
        value={completionData.organization}
        onChange={(event) => handleCompletionChange("organization", event.target.value)}
       />
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
       <Field>
        <FieldLabel htmlFor="password">Пароль</FieldLabel>
        <Input
         id="password"
         type="password"
         value={completionData.password}
         onChange={(event) => handleCompletionChange("password", event.target.value)}
         required
        />
       </Field>
       <Field>
        <FieldLabel htmlFor="confirm-password">Подтвердите пароль</FieldLabel>
        <Input
         id="confirm-password"
         type="password"
         value={completionData.confirmPassword}
         onChange={(event) =>
          handleCompletionChange("confirmPassword", event.target.value)
         }
         required
        />
       </Field>
      </div>

      {error ? <p className="text-sm text-destructive">{error}</p> : null}

      <DialogFooter>
       <Button type="submit" disabled={loading}>
        {loading ? "Создаём..." : "Завершить регистрацию"}
       </Button>
      </DialogFooter>
     </form>
    </DialogContent>
   </Dialog>
  </>
 );
}
