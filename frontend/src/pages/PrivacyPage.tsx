import { motion } from "framer-motion";
import {
 ArrowLeft,
 Cookie,
 Database,
 FileText,
 HardDriveDownload,
 Mail,
 ScrollText,
 ShieldCheck,
 UserCog,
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

const LAST_UPDATED = "19 апреля 2026";

interface Section {
 id: string;
 title: string;
 body: string[];
}

const sections: Section[] = [
 {
  id: "operator",
  title: "1. Оператор персональных данных",
  body: [
   "Оператором персональных данных выступает администрация сервиса CURSA. Контактный адрес: privacy@cursa.app.",
  ],
 },
 {
  id: "data",
  title: "2. Какие данные мы собираем",
  body: [
   "Регистрационные данные: имя (по желанию), адрес электронной почты, хешированный пароль.",
   "Данные о проверках: загружаемые файлы работ, результаты анализа, история проверок.",
   "Технические данные: IP-адрес, тип и версия браузера, операционная система, дата и время визита, cookie.",
   "Дополнительные данные: всё, что вы добровольно присылаете через формы обратной связи.",
  ],
 },
 {
  id: "purpose",
  title: "3. Цели обработки",
  body: [
   "Идентификация пользователя, предоставление функциональности (проверка работ, хранение отчётов, история), связь по вопросам обслуживания, улучшение качества Сервиса, выполнение требований законодательства РФ.",
  ],
 },
 {
  id: "legal",
  title: "4. Правовые основания",
  body: [
   "Обработка осуществляется на основании согласия Пользователя, которое даётся при регистрации и использовании Сервиса, а также в связи с исполнением Пользовательского соглашения.",
  ],
 },
 {
  id: "sharing",
  title: "5. Передача данных третьим лицам",
  body: [
   "Мы не передаём персональные данные третьим лицам, за исключением случаев, предусмотренных законодательством РФ.",
   "Для работы Сервиса могут привлекаться технические партнёры (хостинг, инфраструктура, аналитика), обязанные соблюдать конфиденциальность и применять аналогичные меры защиты.",
  ],
 },
 {
  id: "retention",
  title: "6. Сроки хранения",
  body: [
   "Данные хранятся до удаления учётной записи или пока это необходимо для достижения целей обработки. Загруженные файлы можно удалить самостоятельно в разделе «История».",
  ],
 },
 {
  id: "security",
  title: "7. Меры защиты",
  body: [
   "HTTPS/TLS для трафика, хеширование паролей, разграничение ролей и доступа, резервное копирование, мониторинг инцидентов, регулярное обновление ПО.",
  ],
 },
 {
  id: "rights",
  title: "8. Права пользователя",
  body: [
   "Вы можете получить информацию о своих данных, требовать их уточнения, блокирования или уничтожения, отозвать согласие на обработку. Запросы — на privacy@cursa.app.",
  ],
 },
 {
  id: "cookies",
  title: "9. Cookie-файлы",
  body: [
   "Сервис использует файлы cookie для работы интерфейса и анализа посещаемости. Подробнее — в Политике в отношении файлов cookie.",
  ],
 },
 {
  id: "changes",
  title: "10. Изменения Политики",
  body: [
   "Мы можем обновлять Политику. Актуальная версия всегда доступна по адресу /privacy.",
  ],
 },
];

const dataGlance = [
 {
  icon: UserCog,
  title: "Аккаунт",
  description: "Email, имя, пароль в хеш-виде",
 },
 {
  icon: FileText,
  title: "Работы",
  description: "Файлы, отчёты, история проверок",
 },
 {
  icon: HardDriveDownload,
  title: "Технические",
  description: "IP, браузер, cookie, метрики",
 },
];

const sectionVariants = {
 hidden: { opacity: 0, y: 12 },
 show: { opacity: 1, y: 0 },
};

const PrivacyPage: FC = () => {
 return (
  <AppPageLayout
   title="Политика конфиденциальности"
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
         Документы · Конфиденциальность
        </div>
        <CardTitle className="text-3xl font-semibold tracking-[-0.04em] text-foreground sm:text-4xl">
         Политика конфиденциальности
        </CardTitle>
        <CardDescription className="max-w-2xl text-sm leading-6 text-muted-foreground">
         Мы обрабатываем персональные данные в соответствии с Федеральным законом от
         27.07.2006 № 152-ФЗ «О персональных данных». Ниже — как именно.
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
         152-ФЗ
        </Badge>
       </div>
      </div>
      <div className="flex size-14 items-center justify-center rounded-2xl border border-border bg-background/60 text-foreground">
       <ShieldCheck className="size-6" />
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
    {dataGlance.map((item) => (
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
         {section.body.map((text, i) => (
          <p key={i}>{text}</p>
         ))}
         {section.id === "cookies" ? (
          <div className="flex flex-wrap gap-2 pt-1">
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
        <Database className="size-4" />
       </div>
       <div>
        <div className="text-sm font-semibold text-foreground">
         Запрос на работу с вашими данными
        </div>
        <div className="mt-1 text-sm leading-6 text-muted-foreground">
         Уточнение, блокирование, удаление, отзыв согласия — напишите нам.
        </div>
       </div>
      </div>
      <Button
       asChild
       variant="outline"
       className="gap-2 border-border bg-transparent text-foreground hover:bg-[rgba(28,28,28,0.04)]"
      >
       <a href="mailto:privacy@cursa.app">
        <Mail className="size-4" />
        privacy@cursa.app
       </a>
      </Button>
     </CardContent>
    </Card>
   </motion.section>
  </AppPageLayout>
 );
};

export default PrivacyPage;
