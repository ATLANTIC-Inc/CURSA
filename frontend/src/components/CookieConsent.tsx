import { AnimatePresence, motion } from "framer-motion";
import { Cookie, X } from "lucide-react";
import { FC, useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";

import { Button } from "./ui/button";
import { cn } from "../lib/utils";

const STORAGE_KEY = "cursa_cookie_consent";
const CONSENT_VERSION = 1;

type ConsentValue = "all" | "necessary";

interface ConsentRecord {
 value: ConsentValue;
 ts: number;
 version: number;
}

const hasWindow = (): boolean => typeof window !== "undefined";

const readConsent = (): ConsentRecord | null => {
 if (!hasWindow()) return null;
 try {
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (!raw) return null;
  const parsed = JSON.parse(raw) as ConsentRecord;
  if (parsed?.version !== CONSENT_VERSION) return null;
  return parsed;
 } catch {
  return null;
 }
};

const writeConsent = (value: ConsentValue) => {
 if (!hasWindow()) return;
 try {
  const record: ConsentRecord = {
   value,
   ts: Date.now(),
   version: CONSENT_VERSION,
  };
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(record));
 } catch {
  // ignore storage errors (private mode, quota, etc.)
 }
};

const CookieConsent: FC = () => {
 const [open, setOpen] = useState<boolean>(false);

 useEffect(() => {
  const t = window.setTimeout(() => {
   if (!readConsent()) setOpen(true);
  }, 600);
  return () => window.clearTimeout(t);
 }, []);

 useEffect(() => {
  const handler = () => setOpen(true);
  window.addEventListener("cursa:open-cookie-consent", handler);
  return () => window.removeEventListener("cursa:open-cookie-consent", handler);
 }, []);

 const accept = (value: ConsentValue) => {
  writeConsent(value);
  setOpen(false);
 };

 return (
  <AnimatePresence>
   {open ? (
    <motion.div
     key="cookie-consent"
     role="dialog"
     aria-live="polite"
     aria-label="Согласие на использование cookie"
     initial={{ opacity: 0, y: 24 }}
     animate={{ opacity: 1, y: 0 }}
     exit={{ opacity: 0, y: 16 }}
     transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
     className={cn(
      "fixed inset-x-3 bottom-3 z-[60] mx-auto max-w-[920px]",
      "sm:inset-x-4 sm:bottom-4 md:inset-x-6 md:bottom-6",
     )}
    >
     <div
      className={cn(
       "relative overflow-hidden rounded-[12px] border border-border bg-card text-card-foreground",
       "shadow-[0_18px_48px_-24px_rgba(0,0,0,0.45)] backdrop-blur",
      )}
     >
      <div className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:gap-5 sm:p-5">
       <div className="flex shrink-0 items-start gap-3">
        <div
         className={cn(
          "flex size-10 items-center justify-center rounded-2xl border border-border",
          "bg-[rgba(28,28,28,0.03)] text-foreground",
         )}
        >
         <Cookie className="size-4" />
        </div>
        <div className="space-y-1 sm:hidden">
         <div className="text-sm font-semibold text-foreground">Мы используем cookie</div>
         <p className="text-[13px] leading-5 text-muted-foreground">
          Необходимые cookie — для работы сервиса, функциональные и аналитические — чтобы
          запоминать настройки и улучшать продукт.
         </p>
        </div>
       </div>

       <div className="hidden flex-1 sm:block">
        <div className="flex items-center gap-2">
         <div className="text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
          Cookies
         </div>
         <span className="text-[11px] text-muted-foreground/60">·</span>
         <div className="text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
          Согласие
         </div>
        </div>
        <div className="mt-1 text-sm font-semibold text-foreground">
         Мы используем cookie, чтобы CURSA работал быстрее и удобнее
        </div>
        <p className="mt-1 text-[13px] leading-5 text-muted-foreground">
         Подробнее в{" "}
         <RouterLink
          to="/cookies"
          className="underline underline-offset-4 transition-colors hover:text-foreground"
         >
          политике cookie
         </RouterLink>{" "}
         и{" "}
         <RouterLink
          to="/privacy"
          className="underline underline-offset-4 transition-colors hover:text-foreground"
         >
          политике конфиденциальности
         </RouterLink>
         .
        </p>
       </div>

       <p className="text-[13px] leading-5 text-muted-foreground sm:hidden">
        Подробнее в{" "}
        <RouterLink
         to="/cookies"
         className="underline underline-offset-4 transition-colors hover:text-foreground"
        >
         политике cookie
        </RouterLink>{" "}
        и{" "}
        <RouterLink
         to="/privacy"
         className="underline underline-offset-4 transition-colors hover:text-foreground"
        >
         политике конфиденциальности
        </RouterLink>
        .
       </p>

       <div className="flex shrink-0 flex-col gap-2 sm:flex-row sm:items-center">
        <Button
         variant="outline"
         size="sm"
         onClick={() => accept("necessary")}
         className="h-9 border-border bg-transparent px-4 text-foreground hover:bg-[rgba(28,28,28,0.04)]"
        >
         Только необходимые
        </Button>
        <Button
         size="sm"
         onClick={() => accept("all")}
         className="h-9 px-4 font-semibold"
        >
         Принять все
        </Button>
       </div>

       <button
        type="button"
        aria-label="Закрыть"
        onClick={() => accept("necessary")}
        className={cn(
         "absolute right-2 top-2 hidden size-7 items-center justify-center rounded-md text-muted-foreground transition-colors",
         "hover:bg-[rgba(28,28,28,0.04)] hover:text-foreground sm:flex",
        )}
       >
        <X className="size-3.5" />
       </button>
      </div>
     </div>
    </motion.div>
   ) : null}
  </AnimatePresence>
 );
};

export default CookieConsent;
