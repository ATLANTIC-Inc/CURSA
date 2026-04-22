# Reports Fix UX — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Убрать информационную перегрузку после нажатия «Исправить автоматически» — карточка перестраивается с компактным числовым рядом «было/стало» и раскрывашкой для деталей вместо нескольких параллельных блоков.

**Architecture:** Новый компонент `CorrectionResult` (в том же файле) принимает данные и рендерит числовой ряд + управляемую раскрывашку. Карточка в `ReportPage` делегирует ему весь post-correction рендеринг; старые inline-блоки удаляются. В fallback-состоянии карточка использует нейтральные CSS-классы и `initialGrade` вместо `activeGrade`.

**Tech Stack:** React, TypeScript, Tailwind CSS, framer-motion (уже подключён), lucide-react, Testing Library + Jest

---

## File Map

| Файл | Изменение |
|---|---|
| `frontend/src/pages/ReportPage.tsx` | Добавить `CorrectionResult`, удалить 4 inline-блока, реструктурировать `CardContent` |
| `frontend/src/pages/__tests__/ReportPage.test.js` | Обновить существующий тест, добавить тесты для CorrectionResult и fallback |

---

## Task 1: Обновить тесты — они должны упасть

**Files:**
- Modify: `frontend/src/pages/__tests__/ReportPage.test.js`

- [ ] **Step 1.1: Заменить устаревшее assertion на новые**

В файле `frontend/src/pages/__tests__/ReportPage.test.js` найди строку 127:
```js
expect(screen.getByText("Автоисправляемых типов: было 1, исправлено 1, осталось 0.")).toBeVisible();
```

Замени её и строки после неё (конец теста `starts autocorrect and switches primary action to download`) следующим:

```js
  // после автокоррекции: числовой ряд "Было / Стало" виден
  expect(screen.getByText("Было")).toBeVisible();
  expect(screen.getByText("Стало")).toBeVisible();

  // текст с autofixable-типами скрыт внутри закрытой раскрывашки
  expect(
    screen.queryByText(/Автоисправляемых типов/),
  ).not.toBeInTheDocument();

  // кнопка раскрывашки присутствует
  expect(screen.getByRole("button", { name: /Подробности исправления/i })).toBeInTheDocument();
 });
```

- [ ] **Step 1.2: Добавить тест — раскрывашка показывает детали**

Добавь после закрывающей скобки теста выше:

```js
 test("details toggle reveals autofixable summary", async () => {
  mockLocation.mockReturnValue({
   state: {
    fileName: "report.docx",
    profileId: "bgpu_2023",
    profileName: "GOST",
    reportData: {
     document_token: "session-abc",
     check_results: {
      total_issues_count: 2,
      issues: [
       { type: "font", severity: "high", description: "Font mismatch", location: "P1", auto_fixable: true },
       { type: "spacing", severity: "medium", description: "Spacing issue", location: "P2", auto_fixable: true },
      ],
     },
    },
   },
  });

  mockAutocorrect.mockResolvedValue({
   success: true,
   corrected_file_path: "report_corrected.docx",
   check_results: { total_issues_count: 0, issues: [] },
   improvement: { before_total_issues: 2, after_total_issues: 0, resolved_total_issues: 2 },
   quality_metrics: { autofixable_before: 2, autofixable_after: 0, autofixable_fixed: 2 },
  });

  renderPage();
  fireEvent.click(screen.getByTestId("report-primary-action"));

  await waitFor(() =>
   expect(screen.getByRole("button", { name: /Подробности исправления/i })).toBeInTheDocument(),
  );

  // по умолчанию текст скрыт
  expect(screen.queryByText(/Автоисправляемых типов/)).not.toBeInTheDocument();

  // открываем раскрывашку
  fireEvent.click(screen.getByRole("button", { name: /Подробности исправления/i }));

  expect(screen.getByText(/Автоисправляемых типов: было 2, исправлено 2, осталось 0\./)).toBeVisible();
 });
```

- [ ] **Step 1.3: Добавить тест — fallback-состояние**

```js
 test("fallback state shows neutral message without alarming color", async () => {
  mockLocation.mockReturnValue({
   state: {
    fileName: "thesis.docx",
    profileId: "bgpu_2023",
    profileName: "GOST",
    reportData: {
     document_token: "session-fallback",
     check_results: {
      total_issues_count: 5,
      issues: [
       { type: "font", severity: "high", description: "Font issue", location: "P1", auto_fixable: true },
      ],
     },
    },
   },
  });

  mockAutocorrect.mockResolvedValue({
   success: false,
   corrected_file_path: "thesis_original.docx",
   check_results: {
    total_issues_count: 5,
    issues: [
     { type: "font", severity: "high", description: "Font issue", location: "P1", auto_fixable: true },
    ],
   },
   improvement: { before_total_issues: 1, after_total_issues: 1 },
   quality_metrics: { fallback_applied: true, autofixable_before: 1, autofixable_after: 0, autofixable_fixed: 0 },
   degradation_detected: true,
  });

  renderPage();
  fireEvent.click(screen.getByTestId("report-primary-action"));

  await waitFor(() =>
   expect(
    screen.getByText(/Автоисправление не применено/),
   ).toBeVisible(),
  );

  // числовой ряд показывает одинаковое число
  const allOnes = screen.getAllByText("1");
  expect(allOnes.length).toBeGreaterThanOrEqual(2);

  // нейтральная пилюля
  expect(screen.getByText(/без изм\./)).toBeVisible();

  // кнопка раскрывашки в fallback-режиме
  expect(screen.getByRole("button", { name: /Почему не получилось/i })).toBeInTheDocument();
 });
```

- [ ] **Step 1.4: Прогнать тесты — убедиться что они падают**

```bash
cd frontend && npx react-scripts test --watchAll=false --testPathPattern="ReportPage" 2>&1 | tail -30
```

Ожидаемый результат: FAIL (тесты не находят "Было", "Стало", "Подробности исправления").

---

## Task 2: Добавить компонент `CorrectionResult` в ReportPage.tsx

**Files:**
- Modify: `frontend/src/pages/ReportPage.tsx` — добавить компонент после `CategoryBreakdown`

- [ ] **Step 2.1: Добавить интерфейс `CorrectionResultProps`**

Найди в файле интерфейс `CategoryStat` (около строки 117). После него добавь:

```ts
interface CorrectionResultProps {
 fallbackApplied: boolean;
 initialCount: number;
 currentCount: number;
 correctionDiff?: CorrectionDiff;
 backendWarnings: string[];
 autofixableBefore: number;
 autofixableFixed: number;
 autofixableAfter: number;
 attemptedAfterTotalIssues?: number | null;
}
```

- [ ] **Step 2.2: Добавить компонент `CorrectionResult`**

Найди объявление `const CategoryBreakdown: FC<{` (около строки 866). Непосредственно перед ним добавь:

```tsx
const CorrectionResult: FC<CorrectionResultProps> = ({
 fallbackApplied,
 initialCount,
 currentCount,
 correctionDiff,
 backendWarnings,
 autofixableBefore,
 autofixableFixed,
 autofixableAfter,
 attemptedAfterTotalIssues,
}) => {
 const [detailsOpen, setDetailsOpen] = useState(false);
 const delta = initialCount - currentCount;

 const hasDetails =
  Boolean(correctionDiff?.fixed_by_type && Object.keys(correctionDiff.fixed_by_type).length > 0) ||
  Boolean(correctionDiff?.regressions_by_type && Object.keys(correctionDiff.regressions_by_type).length > 0) ||
  backendWarnings.length > 0 ||
  autofixableBefore > 0;

 return (
  <div className="space-y-3">
   {/* Numbers row */}
   <div className="flex items-center gap-2 sm:gap-3">
    <div className="flex-1 rounded-2xl border border-red-500/20 bg-red-500/5 px-4 py-3 text-center">
     <span className="block text-[10px] font-semibold uppercase tracking-[0.2em] text-red-600 dark:text-red-400">
      Было
     </span>
     <span className="mt-1 block text-3xl font-semibold leading-none text-foreground">
      {initialCount}
     </span>
     <span className="mt-1 block text-[11px] text-muted-foreground">типов нарушений</span>
    </div>

    <div
     className={cn(
      "shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold",
      fallbackApplied
       ? "bg-amber-500/10 text-amber-700 dark:text-amber-300"
       : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
     )}
    >
     {fallbackApplied ? "= без изм." : `− ${delta}`}
    </div>

    <div
     className={cn(
      "flex-1 rounded-2xl border px-4 py-3 text-center",
      fallbackApplied
       ? "border-amber-500/20 bg-amber-500/5"
       : "border-emerald-500/20 bg-emerald-500/5",
     )}
    >
     <span
      className={cn(
       "block text-[10px] font-semibold uppercase tracking-[0.2em]",
       fallbackApplied
        ? "text-amber-600 dark:text-amber-400"
        : "text-emerald-600 dark:text-emerald-400",
      )}
     >
      Стало
     </span>
     <span className="mt-1 block text-3xl font-semibold leading-none text-foreground">
      {currentCount}
     </span>
     <span className="mt-1 block text-[11px] text-muted-foreground">
      {fallbackApplied
       ? "исходный файл"
       : currentCount > 0
        ? "требуют правки вручную"
        : "нарушений не осталось"}
     </span>
    </div>
   </div>

   {/* Neutral message for fallback */}
   {fallbackApplied ? (
    <p className="rounded-2xl border border-border bg-[rgba(28,28,28,0.03)] px-4 py-3 text-sm text-muted-foreground">
     Автоисправление не применено — система не смогла улучшить документ без новых нарушений. Исходный файл сохранён.
    </p>
   ) : null}

   {/* Collapsible details */}
   {hasDetails ? (
    <div className="rounded-2xl border border-border bg-[rgba(28,28,28,0.02)]">
     <button
      type="button"
      onClick={() => setDetailsOpen((prev) => !prev)}
      className="flex w-full select-none items-center justify-between px-4 py-3 text-[11px] font-semibold uppercase tracking-[0.24em] text-muted-foreground hover:text-foreground"
      aria-expanded={detailsOpen}
     >
      {fallbackApplied ? "Почему не получилось" : "Подробности исправления"}
      <ChevronDown className={cn("size-3.5 transition-transform", detailsOpen && "rotate-180")} />
     </button>

     {detailsOpen ? (
      <div className="space-y-4 px-4 pb-4">
       {correctionDiff?.fixed_by_type && Object.keys(correctionDiff.fixed_by_type).length > 0 ? (
        <div>
         <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
          <span className="inline-block size-2 rounded-full bg-emerald-500" />
          Устранено автоматически (−{correctionDiff.total_fixed ?? 0})
         </p>
         <ul className="space-y-1">
          {Object.entries(correctionDiff.fixed_by_type).map(([type, count]) => (
           <li
            key={type}
            className="flex items-center justify-between gap-2 text-xs text-muted-foreground"
           >
            <span className="truncate">{ISSUE_TYPE_LABELS[type] ?? type}</span>
            <span className="shrink-0 rounded-full bg-emerald-500/10 px-2 py-0.5 font-semibold text-emerald-600 dark:text-emerald-400">
             −{count}
            </span>
           </li>
          ))}
         </ul>
        </div>
       ) : null}

       {correctionDiff?.regressions_by_type && Object.keys(correctionDiff.regressions_by_type).length > 0 ? (
        <div>
         <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-amber-600 dark:text-amber-400">
          <span className="inline-block size-2 rounded-full bg-amber-500" />
          Новые нарушения после правок (+{correctionDiff.total_new ?? 0})
         </p>
         <ul className="space-y-1">
          {Object.entries(correctionDiff.regressions_by_type).map(([type, count]) => (
           <li
            key={type}
            className="flex items-center justify-between gap-2 text-xs text-muted-foreground"
           >
            <span className="truncate">{ISSUE_TYPE_LABELS[type] ?? type}</span>
            <span className="shrink-0 rounded-full bg-amber-500/10 px-2 py-0.5 font-semibold text-amber-600 dark:text-amber-400">
             +{count}
            </span>
           </li>
          ))}
         </ul>
        </div>
       ) : null}

       {fallbackApplied && typeof attemptedAfterTotalIssues === "number" ? (
        <p className="text-xs text-muted-foreground opacity-80">
         При попытке исправления замечаний стало больше: {initialCount} → {attemptedAfterTotalIssues}. Подробности — в разделе ниже.
        </p>
       ) : null}

       {backendWarnings.length > 0 ? (
        <p className="text-xs text-muted-foreground opacity-90">{backendWarnings[0]}</p>
       ) : null}

       {autofixableBefore > 0 ? (
        <p className="text-xs text-muted-foreground">
         {fallbackApplied
          ? autofixableFixed > 0
           ? `Автоматические правки отменены из-за ухудшения результата. Корректор исправил ${autofixableFixed} из ${autofixableBefore} автоисправляемых типов, но одновременно создал новые нарушения.`
           : `Автоматические правки отменены — корректор не смог улучшить документ. Автоисправляемых типов: ${autofixableBefore}.`
          : `Автоисправляемых типов: было ${autofixableBefore}, исправлено ${autofixableFixed}, осталось ${autofixableAfter}.`}
        </p>
       ) : null}
      </div>
     ) : null}
    </div>
   ) : null}
  </div>
 );
};
```

- [ ] **Step 2.3: Убедиться что файл компилируется без ошибок TypeScript**

```bash
cd frontend && npx tsc --noEmit 2>&1 | head -20
```

Ожидаемый результат: пока возможны ошибки (компонент объявлен, но ещё не используется). Это нормально, главное — что ошибок в самом `CorrectionResult` нет.

---

## Task 3: Реструктурировать CardContent — удалить старые блоки

**Files:**
- Modify: `frontend/src/pages/ReportPage.tsx:1291-1540`

- [ ] **Step 3.1: Заменить весь блок CardContent главной карточки**

Найди начало `CardContent` главной карточки (строка ~1297: `<CardContent className="space-y-6 p-6 md:p-8">`).

Найди закрывающий тег `</CardContent>` этого блока (строка ~1539).

Замени всё содержимое `CardContent` (включая открывающий и закрывающий теги) следующим:

```tsx
      <CardContent className="space-y-5 p-6 md:p-8">
       {/* ── Шапка: оценка + описание ── */}
       <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
         <h2 className="text-xs font-semibold uppercase tracking-[0.28em] text-muted-foreground">
          {improvementSummary
           ? fallbackApplied
            ? "Результат проверки"
            : "После автокоррекции"
           : "Отчёт проверки"}
         </h2>
         <h1 className="text-3xl font-semibold tracking-[-0.05em] text-foreground md:text-4xl">
          {fallbackApplied ? initialGrade.label : activeGrade.label}
         </h1>
         <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground md:text-base">
          {fallbackApplied ? initialGrade.description : activeGrade.description}
         </p>
         <p className="text-sm text-muted-foreground">
          {fileName} · {resolvedProfileName}
          {typeof analysisTimeMs === "number"
           ? " · " + Math.round(analysisTimeMs) + " мс"
           : null}
         </p>
        </div>

        {!improvementSummary ? (
         <div className="flex flex-col items-start gap-3 lg:items-end">
          <div className="flex flex-wrap justify-start gap-2 lg:justify-end">
           <Badge variant="outline" className="rounded-full px-3 py-1 text-foreground">
            {primaryIssuesCount} {getPluralIssues(primaryIssuesCount)}
           </Badge>
           {autocorrectableIssuesCount > 0 ? (
            <Badge className="rounded-full bg-emerald-500/15 px-3 py-1 text-emerald-600 dark:text-emerald-300">
             <Sparkles className="mr-1 size-3" />
             {autocorrectableIssuesCount} исправимо автоматически
            </Badge>
           ) : null}
          </div>
         </div>
        ) : null}
       </div>

       <Separator className="bg-border/70" />

       {/* ── Результат исправления (только после автокоррекции) ── */}
       {improvementSummary ? (
        <CorrectionResult
         fallbackApplied={fallbackApplied}
         initialCount={initialGroupedIssues.length}
         currentCount={groupedIssues.length}
         correctionDiff={correctionDiff ?? undefined}
         backendWarnings={backendWarnings}
         autofixableBefore={autofixableBefore}
         autofixableFixed={autofixableFixed}
         autofixableAfter={autofixableAfter}
         attemptedAfterTotalIssues={attemptedAfterTotalIssues}
        />
       ) : null}

       {/* ── Кнопки действий ── */}
       <div className="flex flex-wrap gap-2">
        <Button
         data-testid="report-primary-action"
         className="rounded-2xl"
         onClick={correctedFilePath ? handleDownload : handleAutocorrect}
         disabled={
          isDownloading || isCorrecting || (!correctedFilePath && !canStartAutocorrect)
         }
         aria-label={
          correctedFilePath
           ? fallbackApplied
            ? "Скачать безопасный файл"
            : "Скачать исправленный файл"
           : "Исправить автоматически"
         }
        >
         {correctedFilePath ? (
          <Download className="size-4" />
         ) : (
          <Wand2 className="size-4" />
         )}
         {correctedFilePath
          ? isDownloading
           ? "Загрузка..."
           : fallbackApplied
            ? "Скачать безопасный файл"
            : "Скачать исправленный файл"
          : isCorrecting
           ? "Исправляем документ..."
           : "Исправить автоматически"}
        </Button>
        <Button
         variant="outline"
         className="rounded-2xl"
         onClick={() => window.print()}
         aria-label="Распечатать отчёт"
        >
         <Printer className="size-4" />
         Печать
        </Button>
       </div>

       {correctionError ? <p className="text-sm text-red-500">{correctionError}</p> : null}
       {downloadError ? <p className="text-sm text-red-500">{downloadError}</p> : null}
      </CardContent>
```

- [ ] **Step 3.2: Обновить className главной Card для fallback-состояния**

Найди открывающий тег `<Card` главной карточки (строка ~1291-1295):
```tsx
     <Card
      className={cn(
       "rounded-2xl border shadow-none",
       gradeToneClasses[activeGrade.tone],
      )}
     >
```

Замени на:
```tsx
     <Card
      className={cn(
       "rounded-2xl border shadow-none",
       fallbackApplied ? "border-border bg-card" : gradeToneClasses[activeGrade.tone],
      )}
     >
```

- [ ] **Step 3.3: Удалить неиспользуемый импорт `ArrowRight`**

В строке 4 файла найди:
```tsx
    ArrowRight,
```
Удали эту строку (она была нужна только для старого блока сравнения до/после).

- [ ] **Step 3.4: Проверить TypeScript-компиляцию**

```bash
cd frontend && npx tsc --noEmit 2>&1 | head -30
```

Ожидаемый результат: 0 ошибок.

---

## Task 4: Запустить тесты — они должны пройти

**Files:**
- `frontend/src/pages/__tests__/ReportPage.test.js` (только проверка)

- [ ] **Step 4.1: Запустить тесты ReportPage**

```bash
cd frontend && npx react-scripts test --watchAll=false --testPathPattern="ReportPage" 2>&1 | tail -40
```

Ожидаемый результат: все тесты PASS.

Если тест `starts autocorrect...` падает на `queryByText(/Автоисправляемых типов/)` — значит текст всё ещё рендерится вне раскрывашки. Проверь, что старый inline-блок (autofixable row) удалён из CardContent.

Если тест `downloads corrected file...` падает — `correctedFilePath` логика не изменилась, смотри `handleDownload`.

- [ ] **Step 4.2: Запустить весь тест-сьют фронтенда**

```bash
cd frontend && npx react-scripts test --watchAll=false 2>&1 | tail -20
```

Ожидаемый результат: все тесты PASS. Если падает что-то несвязанное с нашими изменениями — проигнорируй.

---

## Task 5: Финальная проверка и коммит

- [ ] **Step 5.1: Визуальная проверка в браузере**

Запусти dev-сервер и открой страницу отчёта:

```bash
cd frontend && npm start
```

Проверь три состояния:
1. До нажатия: карточка с оценкой, бейджи, кнопка «Исправить» — всё как раньше
2. После нажатия (success): числа «Было / Стало», кнопка «Подробности исправления», кнопка «Скачать»
3. Кнопка «Подробности» раскрывает детали по типам

Для быстрой проверки fallback-состояния: можешь временно вернуть `fallbackApplied = true` в коде или использовать реальный документ.

- [ ] **Step 5.2: Коммит**

```bash
cd frontend && git add src/pages/ReportPage.tsx src/pages/__tests__/ReportPage.test.js
git commit -m "feat: replace info-overload correction blocks with CorrectionResult component

Progressive disclosure: compact before/after numbers row visible by default,
all details (fixed types, regressions, autofixable counts) behind collapsible.
Fallback state uses neutral card styling and initialGrade instead of activeGrade.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Self-Review

**Spec coverage:**
- ✅ 4 состояния карточки (до, loading, success, fallback) — все покрыты
- ✅ CorrectionResult компонент с нужными пропсами
- ✅ Числовой ряд «было/стало»
- ✅ Раскрывашка с деталями (closed by default)
- ✅ Fallback: нейтральный стиль карточки + initialGrade
- ✅ Fallback: нейтральное сообщение без тревожных цветов
- ✅ Удалены: 4 старых inline-блока (баннер, details, 3-column, autofixable row)
- ✅ Сохранены: correctionError, downloadError под кнопками
- ✅ Граничный случай «нет improvementSummary» — CorrectionResult не рендерится
- ✅ Граничный случай «пустой correctionDiff» — раскрывашка не рендерится (hasDetails=false)

**Placeholder scan:** Нет TBD, TODO, "similar to task N" и пр.

**Type consistency:** `CorrectionResultProps.correctionDiff?: CorrectionDiff` — тип `CorrectionDiff` определён в файле (строка ~82). `correctionDiff ?? undefined` в JSX корректно преобразует `null` (из `currentReport?.quality_metrics?.correction_diff`) в `undefined` для опционального пропса.
