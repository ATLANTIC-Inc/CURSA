import { motion } from "framer-motion";
import {
 ArrowLeft,
 BookOpenCheck,
 Cookie,
 FileText,
 Lock,
 Scale,
 ShieldCheck,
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

interface Section {
 id: string;
 title: string;
 body: Array<string | { label: string; text: string }>;
}

const LAST_UPDATED = "19 апреля 2026";

const sections: Section[] = [
 {
  id: "terms",
  title: "1. Термины и определения",
  body: [
   {
    label: "Сервис",
    text: "программно-аппаратный комплекс CURSA, доступный через веб-интерфейс и обеспечивающий автоматизированную проверку курсовых и иных учебных работ на соответствие требованиям оформления.",
   },
   {
    label: "Пользователь",
    text: "физическое лицо, прошедшее процедуру регистрации и использующее Сервис.",
   },
   {
    label: "Контент",
    text: "загружаемые Пользователем файлы (DOCX, PDF и др.) и иные материалы, обрабатываемые Сервисом.",
   },
  ],
 },
 {
  id: "scope",
  title: "2. Предмет соглашения",
  body: [
   "Сервис предоставляет возможность загрузки учебных работ, их автоматической проверки на соответствие методическим требованиям, получения отчётов, рекомендаций и сохранения истории проверок.",
   "Сервис предоставляется «как есть». Администрация не гарантирует бесперебойность работы, полное соответствие ожиданиям Пользователя и абсолютную точность автоматических проверок.",
  ],
 },
 {
  id: "registration",
  title: "3. Регистрация и учётная запись",
  body: [
   "Для получения полного доступа к функциональности Сервиса необходимо создать учётную запись, указав актуальный адрес электронной почты.",
   "Пользователь обязуется предоставлять достоверные сведения и поддерживать их в актуальном состоянии.",
   "Пользователь несёт ответственность за сохранность учётных данных и за все действия, совершённые под его аккаунтом.",
  ],
 },
 {
  id: "rights",
  title: "4. Права и обязанности сторон",
  body: [
   "Пользователь имеет право использовать Сервис в личных и учебных целях, загружать собственные работы, получать отчёты и скачивать результаты проверки.",
   "Пользователь обязуется не загружать материалы, нарушающие законодательство РФ, авторские и смежные права третьих лиц, содержащие вредоносный код или персональные данные иных лиц без согласия последних.",
   "Администрация вправе ограничить или заблокировать доступ в случае нарушения условий настоящего Соглашения.",
  ],
 },
 {
  id: "ip",
  title: "5. Интеллектуальная собственность",
  body: [
   "Все права на Сервис, включая дизайн, программный код, тексты, графику, логотипы и товарные знаки, принадлежат администрации CURSA.",
   "Пользователь сохраняет все права на загружаемый им Контент. Загружая работу, Пользователь предоставляет Сервису неисключительную лицензию на её обработку исключительно в целях предоставления функциональности Сервиса.",
  ],
 },
 {
  id: "liability",
  title: "6. Ограничение ответственности",
  body: [
   "Сервис не является заменой оценки преподавателя или рецензента. Результаты автоматической проверки носят рекомендательный характер.",
   "Администрация не несёт ответственности за прямые или косвенные убытки, возникшие в результате использования или невозможности использования Сервиса.",
  ],
 },
 {
  id: "data",
  title: "7. Персональные данные и cookies",
  body: [
   "Обработка персональных данных осуществляется в соответствии с Политикой конфиденциальности.",
   "Использование файлов cookie регулируется Политикой в отношении файлов cookie.",
  ],
 },
 {
  id: "changes",
  title: "8. Изменение условий",
  body: [
   "Администрация вправе в одностороннем порядке вносить изменения в настоящее Соглашение. Новая редакция вступает в силу с момента её публикации.",
   "Продолжение использования Сервиса после внесения изменений означает согласие с новой редакцией.",
  ],
 },
 {
  id: "final",
  title: "9. Заключительные положения",
  body: [
   "Соглашение регулируется законодательством Российской Федерации.",
   "Все споры подлежат разрешению путём переговоров, а при невозможности — в порядке, установленном действующим законодательством.",
  ],
 },
];

const highlights = [
 {
  icon: ShieldCheck,
  title: "Ваши данные защищены",
  description: "Шифрование TLS, хеширование паролей, разграничение доступа.",
 },
 {
  icon: BookOpenCheck,
  title: "Проверки — рекомендации",
  description: "Автоматический отчёт не заменяет оценку преподавателя.",
 },
 {
  icon: Lock,
  title: "Контент остаётся вашим",
  description: "Мы обрабатываем файлы только ради работы Сервиса.",
 },
];

const sectionVariants = {
 hidden: { opacity: 0, y: 12 },
 show: { opacity: 1, y: 0 },
};

const TermsPage: FC = () => {
 return (
  <AppPageLayout
   title="Пользовательское соглашение"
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
         Документы · Правовая информация
        </div>
        <CardTitle className="text-3xl font-semibold tracking-[-0.04em] text-foreground sm:text-4xl">
         Пользовательское соглашение
        </CardTitle>
        <CardDescription className="max-w-2xl text-sm leading-6 text-muted-foreground">
         Настоящее соглашение регулирует отношения между администрацией сервиса CURSA и
         пользователем. Регистрируясь или используя Сервис, вы подтверждаете, что ознакомились
         с условиями и принимаете их без оговорок.
        </CardDescription>
       </div>
       <div className="flex flex-wrap items-center gap-2">
        <Badge
         variant="outline"
         className="border-border bg-background/60 px-3 py-1 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground"
        >
         Обновлено {LAST_UPDATED}
        </Badge>
        <Badge
         variant="outline"
         className="border-border bg-background/60 px-3 py-1 text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground"
        >
         Редакция 1.0
        </Badge>
       </div>
      </div>
      <div className="flex size-14 items-center justify-center rounded-2xl border border-border bg-background/60 text-foreground">
       <Scale className="size-6" />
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
    {highlights.map((item) => (
     <Card key={item.title} className="border-border bg-card shadow-none">
      <CardHeader className="gap-3 pb-3">
       <div className="flex size-9 items-center justify-center rounded-xl border border-border bg-[rgba(28,28,28,0.03)] text-foreground">
        <item.icon className="size-4" />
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
    transition={{ duration: 0.35, delay: 0.08 }}
    className="grid gap-6 md:grid-cols-[220px_1fr]"
   >
    <aside className="md:sticky md:top-6 md:self-start">
     <Card className="border-border bg-card shadow-none">
      <CardHeader className="gap-2 pb-3">
       <div className="text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
        Содержание
       </div>
      </CardHeader>
      <CardContent className="pt-0">
       <nav className="flex flex-col gap-1 text-sm">
        {sections.map((section) => (
         <a
          key={section.id}
          href={`#${section.id}`}
          className="rounded-md px-2 py-1.5 text-muted-foreground transition-colors hover:bg-[rgba(28,28,28,0.04)] hover:text-foreground"
         >
          {section.title}
         </a>
        ))}
       </nav>
      </CardContent>
     </Card>
    </aside>

    <Card className="border-border bg-card shadow-none">
     <CardContent className="space-y-8 p-6 md:p-8">
      {sections.map((section, idx) => (
       <section key={section.id} id={section.id} className="space-y-3 scroll-mt-24">
        <h2 className="text-xl font-semibold tracking-tight text-foreground">
         {section.title}
        </h2>
        <div className="space-y-3 text-sm leading-7 text-muted-foreground">
         {section.body.map((item, i) =>
          typeof item === "string" ? (
           <p key={i}>{item}</p>
          ) : (
           <p key={i}>
            <span className="font-medium text-foreground">{item.label}</span>
            {" — "}
            {item.text}
           </p>
          ),
         )}
         {section.id === "data" ? (
          <div className="flex flex-wrap gap-2 pt-1">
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
            <RouterLink to="/cookies">
             <Cookie className="size-3.5" />
             Политика cookies
            </RouterLink>
           </Button>
          </div>
         ) : null}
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
    transition={{ duration: 0.35, delay: 0.1 }}
   >
    <Card className="border-border bg-card shadow-none">
     <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3">
       <div className="mt-0.5 rounded-2xl border border-border bg-[rgba(28,28,28,0.03)] p-2 text-foreground">
        <FileText className="size-4" />
       </div>
       <div>
        <div className="text-sm font-semibold text-foreground">
         Остались вопросы по соглашению?
        </div>
        <div className="mt-1 text-sm leading-6 text-muted-foreground">
         Напишите нам — ответим в течение рабочего дня.
        </div>
       </div>
      </div>
      <Button
       asChild
       variant="outline"
       className="border-border bg-transparent text-foreground hover:bg-[rgba(28,28,28,0.04)]"
      >
       <a href="mailto:support@cursa.app">support@cursa.app</a>
      </Button>
     </CardContent>
    </Card>
   </motion.section>
  </AppPageLayout>
 );
};

export default TermsPage;
