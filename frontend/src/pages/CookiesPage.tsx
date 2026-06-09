import { motion } from "framer-motion";
import {
 ArrowLeft,
 BarChart3,
 Cookie,
 ScrollText,
 Settings2,
 ShieldCheck,
 Sparkles,
} from "lucide-react";
import { FC } from "react";
import { Link as RouterLink } from "react-router-dom";

import AppPageLayout from "../components/layout/AppPageLayout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import {
 Card,
 CardContent,
 CardDescription,
 CardHeader,
 CardTitle,
} from "../components/ui/card";
import { Separator } from "../components/ui/separator";
import {
 Table,
 TableBody,
 TableCell,
 TableHead,
 TableHeader,
 TableRow,
} from "../components/ui/table";

const LAST_UPDATED = "19 апреля 2026";

type Category = "Необходимые" | "Функциональные" | "Аналитические";

interface CookieRow {
 name: string;
 purpose: string;
 category: Category;
 lifetime: string;
}

const rows: CookieRow[] = [
 {
  name: "access_token / refresh_token",
  purpose: "Поддержание сессии авторизованного пользователя",
  category: "Необходимые",
  lifetime: "Сессия / 30 дней",
 },
 {
  name: "cursa_color_mode",
  purpose: "Запоминает выбранную тему (светлая / тёмная)",
  category: "Функциональные",
  lifetime: "12 месяцев",
 },
 {
  name: "cursa_cookie_consent",
  purpose: "Фиксирует выбор пользователя в баннере согласия",
  category: "Необходимые",
  lifetime: "12 месяцев",
 },
 {
  name: "cursa_last_profile",
  purpose: "Запоминает последний использованный профиль проверки",
  category: "Функциональные",
  lifetime: "6 месяцев",
 },
 {
  name: "_ga / _ga_*",
  purpose: "Обезличенная статистика посещаемости",
  category: "Аналитические",
  lifetime: "до 24 месяцев",
 },
];

const CATEGORY_BADGE: Record<Category, string> = {
 Необходимые: "border-border bg-[rgba(28,28,28,0.04)] text-foreground",
 Функциональные: "border-border bg-[rgba(28,28,28,0.03)] text-muted-foreground",
 Аналитические: "border-border bg-[rgba(28,28,28,0.03)] text-muted-foreground",
};

const categoryCards: Array<{
 icon: typeof ShieldCheck;
 title: Category;
 description: string;
 disable: "Нельзя отключить" | "Можно отключить";
}> = [
 {
  icon: ShieldCheck,
  title: "Необходимые",
  description: "Обеспечивают базовую работу: авторизация, безопасность, согласие.",
  disable: "Нельзя отключить",
 },
 {
  icon: Sparkles,
  title: "Функциональные",
  description: "Запоминают настройки: тему, язык, последний профиль проверки.",
  disable: "Можно отключить",
 },
 {
  icon: BarChart3,
  title: "Аналитические",
  description: "Обезличенная статистика посещаемости для улучшения интерфейса.",
  disable: "Можно отключить",
 },
];

const sections = [
 {
  id: "what",
  title: "1. Что такое cookie",
  body: [
   "Cookie — это небольшие текстовые файлы, которые сохраняются в браузере при посещении сайта. Они позволяют сайту «запоминать» действия и предпочтения пользователя.",
  ],
 },
 {
  id: "manage",
  title: "2. Управление согласием",
  body: [
   "При первом визите появляется баннер согласия. Повторно открыть настройки можно кнопкой «Настройки cookie» в подвале сайта.",
   "Необходимые cookie не требуют согласия — без них Сервис работать не сможет. Функциональные и аналитические cookie включаются только с вашего согласия.",
  ],
 },
 {
  id: "disable",
  title: "3. Отключение cookie",
  body: [
   "Любые cookie можно удалить или заблокировать в настройках браузера. Отключение необходимых cookie может привести к невозможности авторизации и корректной работы Сервиса.",
  ],
 },
];

const sectionVariants = {
 hidden: { opacity: 0, y: 12 },
 show: { opacity: 1, y: 0 },
};

const CookiesPage: FC = () => {
 const openConsent = () => {
  if (typeof window !== "undefined") {
   window.dispatchEvent(new CustomEvent("cursa:open-cookie-consent"));
  }
 };

 return (
  <AppPageLayout
   title="Политика cookies"
   maxWidth="narrow"
   contentClassName="gap-8 px-4 py-6 sm:px-6 lg:px-8 max-w-[960px]"
  >
   <motion.section
    variants={sectionVariants}
    initial="hidden"
    animate="show"
    transition={{ duration: 0.35 }}
   >
    <Card className="overflow-hidden border-border bg-card shadow-none">
     <CardHeader className="gap-4 rounded-[inherit] bg-[rgba(28,28,28,0.03)] sm:flex-row sm:items-start sm:justify-between">
      <div className="space-y-3">
       <div className="flex items-center gap-2">
        <Button
         asChild
         variant="ghost"
         size="sm"
         className="-ml-2 h-7 gap-1 px-2 text-muted-foreground hover:bg-transparent hover:text-foreground"
        >
         <RouterLink to="/">
          <ArrowLeft className="size-3.5" />
          На главную
         </RouterLink>
        </Button>
       </div>
       <div className="space-y-1">
        <div className="text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
         Документы · Cookies
        </div>
        <CardTitle className="text-3xl font-semibold tracking-[-0.04em] text-foreground sm:text-4xl">
         Политика в отношении файлов cookie
        </CardTitle>
        <CardDescription className="max-w-2xl text-sm leading-6 text-muted-foreground">
         Какие файлы cookie использует CURSA, зачем и как управлять согласием.
        </CardDescription>
       </div>
       <div className="flex flex-wrap items-center gap-2">
        <Badge
         variant="outline"
         className="border-border bg-background/60 px-3 py-1 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground"
        >
         Обновлено {LAST_UPDATED}
        </Badge>
        <Button
         size="sm"
         variant="outline"
         onClick={openConsent}
         className="h-8 gap-2 border-border bg-transparent text-foreground hover:bg-[rgba(28,28,28,0.04)]"
        >
         <Settings2 className="size-3.5" />
         Настройки cookie
        </Button>
       </div>
      </div>
      <div className="flex size-14 items-center justify-center rounded-2xl border border-border bg-background/60 text-foreground">
       <Cookie className="size-6" />
      </div>
     </CardHeader>
    </Card>
   </motion.section>

   <motion.section
    variants={sectionVariants}
    initial="hidden"
    animate="show"
    transition={{ duration: 0.35, delay: 0.05 }}
    className="grid gap-4 md:grid-cols-3"
   >
    {categoryCards.map((item) => (
     <Card key={item.title} className="border-border bg-card shadow-none">
      <CardHeader className="gap-3 pb-3">
       <div className="flex items-center justify-between">
        <div className="flex size-9 items-center justify-center rounded-xl border border-border bg-[rgba(28,28,28,0.03)] text-foreground">
         <item.icon className="size-4" />
        </div>
        <Badge
         variant="outline"
         className="border-border bg-background/60 px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.14em] text-muted-foreground"
        >
         {item.disable}
        </Badge>
       </div>
       <CardTitle className="text-[15px] font-semibold tracking-tight text-foreground">
        {item.title}
       </CardTitle>
      </CardHeader>
      <CardContent className="pt-0">
       <p className="text-sm leading-6 text-muted-foreground">{item.description}</p>
      </CardContent>
     </Card>
    ))}
   </motion.section>

   <motion.section
    variants={sectionVariants}
    initial="hidden"
    animate="show"
    transition={{ duration: 0.35, delay: 0.07 }}
   >
    <Card className="border-border bg-card shadow-none">
     <CardHeader className="gap-1 pb-3">
      <CardTitle className="text-xl font-semibold tracking-tight text-foreground">
       Какие cookie мы используем
      </CardTitle>
      <CardDescription>
       Список обновляется по мере развития Сервиса. Имена даны в общем виде — точные значения
       могут содержать технические суффиксы.
      </CardDescription>
     </CardHeader>
     <CardContent className="pt-0">
      <div className="overflow-hidden rounded-xl border border-border">
       <Table>
        <TableHeader>
         <TableRow className="bg-[rgba(28,28,28,0.03)] hover:bg-[rgba(28,28,28,0.03)]">
          <TableHead className="h-10 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
           Имя
          </TableHead>
          <TableHead className="h-10 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
           Назначение
          </TableHead>
          <TableHead className="h-10 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
           Категория
          </TableHead>
          <TableHead className="h-10 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
           Срок
          </TableHead>
         </TableRow>
        </TableHeader>
        <TableBody>
         {rows.map((row) => (
          <TableRow key={row.name} className="hover:bg-[rgba(28,28,28,0.02)]">
           <TableCell className="font-mono text-[13px] text-foreground">
            {row.name}
           </TableCell>
           <TableCell className="text-sm text-muted-foreground">{row.purpose}</TableCell>
           <TableCell>
            <Badge
             variant="outline"
             className={`px-2 py-0.5 text-[11px] font-medium uppercase tracking-[0.12em] ${CATEGORY_BADGE[row.category]}`}
            >
             {row.category}
            </Badge>
           </TableCell>
           <TableCell className="text-sm text-muted-foreground">{row.lifetime}</TableCell>
          </TableRow>
         ))}
        </TableBody>
       </Table>
      </div>
     </CardContent>
    </Card>
   </motion.section>

   <motion.section
    variants={sectionVariants}
    initial="hidden"
    animate="show"
    transition={{ duration: 0.35, delay: 0.09 }}
   >
    <Card className="border-border bg-card shadow-none">
     <CardContent className="space-y-8 p-6 md:p-8">
      {sections.map((section, idx) => (
       <section key={section.id} id={section.id} className="space-y-3 scroll-mt-24">
        <h2 className="text-xl font-semibold tracking-tight text-foreground">
         {section.title}
        </h2>
        <div className="space-y-3 text-sm leading-7 text-muted-foreground">
         {section.body.map((text, i) => (
          <p key={i}>{text}</p>
         ))}
        </div>
        {idx < sections.length - 1 ? <Separator className="mt-6 bg-border" /> : null}
       </section>
      ))}
     </CardContent>
    </Card>
   </motion.section>

   <motion.section
    variants={sectionVariants}
    initial="hidden"
    animate="show"
    transition={{ duration: 0.35, delay: 0.11 }}
   >
    <Card className="border-border bg-card shadow-none">
     <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3">
       <div className="mt-0.5 rounded-2xl border border-border bg-[rgba(28,28,28,0.03)] p-2 text-foreground">
        <ScrollText className="size-4" />
       </div>
       <div>
        <div className="text-sm font-semibold text-foreground">Связанные документы</div>
        <div className="mt-1 text-sm leading-6 text-muted-foreground">
         Наша Политика конфиденциальности и Пользовательское соглашение.
        </div>
       </div>
      </div>
      <div className="flex flex-wrap gap-2">
       <Button
        asChild
        variant="outline"
        size="sm"
        className="h-8 gap-2 border-border bg-transparent text-foreground hover:bg-[rgba(28,28,28,0.04)]"
       >
        <RouterLink to="/privacy">
         <ShieldCheck className="size-3.5" />
         Политика конфиденциальности
        </RouterLink>
       </Button>
       <Button
        asChild
        variant="outline"
        size="sm"
        className="h-8 gap-2 border-border bg-transparent text-foreground hover:bg-[rgba(28,28,28,0.04)]"
       >
        <RouterLink to="/terms">
         <ScrollText className="size-3.5" />
         Пользовательское соглашение
        </RouterLink>
       </Button>
      </div>
     </CardContent>
    </Card>
   </motion.section>
  </AppPageLayout>
 );
};

export default CookiesPage;
