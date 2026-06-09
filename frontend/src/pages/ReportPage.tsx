import { motion } from "framer-motion";
import {
    AlertTriangle,
    ArrowLeft,
    BookOpenCheck,
    CheckCircle2,
    ChevronDown,
    Download,
    Filter,
    ListFilter,
    Printer,
    Search,
    ShieldAlert,
    ShieldCheck,
    Sparkles,
    Wand2,
    X
} from "lucide-react";
import { FC, ReactNode, useCallback, useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { documentsApi, getApiErrorMessage } from "../api/client";
import GameIconsAxolotl from "../components/icons/GameIconsAxolotl";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/card";
import { Input } from "../components/ui/input";
import { Separator } from "../components/ui/separator";
import { cn } from "../lib/utils";
import type {
    BackendCheckIssue,
    IssueCategory,
    IssueSeverity,
    ValidationIssue,
    ValidationReport,
    ValidationResult,
} from "../types";
import "./ReportPage.css";

interface ReportPageProps {
 className?: string;
}

interface DocumentGrade {
 label: string;
 tone: "success" | "warning" | "danger";
 score: 1 | 2 | 3 | 4 | 5;
 description: string;
}

interface GroupedIssue extends ValidationIssue {
 count: number;
 locations: string[];
 type?: string;
 expected?: string;
 actual?: string;
 autocorrect_exhausted?: boolean;
}

interface CorrectionSummary {
 passes_completed?: number;
 total_issues_found?: number;
 total_issues_fixed?: number;
 remaining_issues?: number;
 success_rate?: number;
 duration_seconds?: number;
 actions_by_phase?: Record<string, number>;
 actions_by_type?: Record<string, number>;
 verification_results?: Record<string, { passed?: boolean; message?: string }>;
}

interface ImprovementSummary {
 before_total_issues?: number;
 after_total_issues?: number;
 resolved_total_issues?: number;
 before_font_issues?: number;
 after_font_issues?: number;
 resolved_font_issues?: number;
}

interface CorrectionDiff {
 fixed_by_type?: Record<string, number>;
 regressions_by_type?: Record<string, number>;
 total_fixed?: number;
 total_new?: number;
}

interface QualityMetrics {
 before_total_issues?: number | null;
 after_total_issues?: number | null;
 resolved_total_issues?: number | null;
 completion_percentage?: number | null;
 fallback_applied?: boolean;
 autofixable_before?: number;
 autofixable_after?: number;
 autofixable_fixed?: number;
 attempted_after_total_issues?: number | null;
 attempted_resolved_total_issues?: number | null;
 attempted_completion_percentage?: number | null;
 correction_diff?: CorrectionDiff;
 attempts?: Array<{
  attempt?: number;
  passes?: number;
  after_total_issues?: number;
  completion_percentage?: number | null;
 }>;
}

interface GraduationReadiness {
 status?: "ready" | "almost_ready" | "needs_revision" | "unknown";
 target_completion?: number;
 target_issues_max?: number;
 message?: string;
}

interface CategoryStat {
 total: number;
 high?: number;
 medium?: number;
 low?: number;
 fixable?: number;
}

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

interface Statistics {
 severity?: { high?: number; medium?: number; low?: number };
 categories?: Record<string, CategoryStat>;
 auto_fixable_count?: number;
 issues_by_location?: Record<string, number>;
 total_issues?: number;
}

interface BackendRuleResult {
 rule_id?: number;
 rule_name?: string;
 description?: string;
 issues?: BackendIssueLike[];
}

type BackendIssueLike = BackendCheckIssue & {
 message?: string;
 type?: string;
 expected?: string;
 actual?: string;
 locations?: string[];
 occurrences_count?: number;
};

type ReportPayload = Partial<ValidationReport> & {
 id?: string;
 document_id?: string;
 document_name?: string;
 profile_id?: string;
 profile_name?: string;
 created_at?: string;
 validation_result?: ValidationResult;
 check_results?: {
  total_issues_count?: number;
  issues?: BackendIssueLike[];
  rules_results?: BackendRuleResult[];
  statistics?: Statistics;
  profile?: { name?: string; id?: string };
  score?: number;
  score_100?: number;
  grade?: string;
  score_source?: string;
  completion_percentage?: number;
 };
 score?: number;
 score_100?: number;
 grade?: string;
 score_source?: string;
 corrected_file_path?: string;
 corrected_document_url?: string;
 original_preview_path?: string;
 document_token?: string;
 correction_success?: boolean;
 improvement?: ImprovementSummary;
 report?: CorrectionSummary;
 quality_gate_passed?: boolean;
 quality_gate_passed_raw?: boolean;
 degradation_detected?: boolean;
 degradation_reason?: string;
 quality_metrics?: QualityMetrics;
 warnings?: string[];
 graduation_ready?: boolean;
 graduation_readiness?: GraduationReadiness;
 analysis_time_ms?: number;
 errors?: Array<Partial<ValidationIssue> & { message?: string }>;
 /** New ValidationEngine format — severity-keyed flat lists */
 issues_by_severity?: {
  critical?: BackendIssueLike[];
  error?: BackendIssueLike[];
  warning?: BackendIssueLike[];
  info?: BackendIssueLike[];
 };
 /** New ValidationEngine format — per-validator result list */
 validators?: Array<{
  validator_name: string;
  passed: boolean;
  issues?: BackendIssueLike[];
  execution_time?: number;
 }>;
 summary?: {
  total_issues?: number;
  critical?: number;
  errors?: number;
  warnings?: number;
  info?: number;
 };
};

interface LocationState {
 reportData: ReportPayload;
 fileName: string;
 profileId: string;
 profileName: string;
}

interface StatsCardProps {
 value: number;
 title: string;
 subtitle?: string;
 icon: ReactNode;
 toneClassName: string;
}

interface IssueItemProps {
 issue: GroupedIssue;
}

const fadeUp = {
 hidden: { opacity: 0, y: 16 },
 show: { opacity: 1, y: 0, transition: { duration: 0.32, ease: [0.22, 1, 0.36, 1] } },
};

const ISSUE_TYPE_LABELS: Record<string, string> = {
 font_name: "Шрифт (название)",
 font_size: "Шрифт (размер)",
 font_bold: "Жирное начертание",
 font_consistency: "Единообразие шрифта",
 line_spacing: "Межстрочный интервал",
 first_line_indent: "Отступ первой строки",
 paragraph_alignment: "Выравнивание текста",
 left_margin: "Левое поле",
 right_margin: "Правое поле",
 top_margin: "Верхнее поле",
 bottom_margin: "Нижнее поле",
 heading_alignment: "Выравнивание заголовка",
 heading_font_size: "Размер шрифта заголовка",
 heading_bold: "Жирность заголовка",
 heading_period: "Точка в конце заголовка",
 heading_dot: "Точка в конце заголовка",
 heading_spacing_before: "Интервал перед заголовком",
 heading_spacing_after: "Интервал после заголовка",
 h2_alignment: "Выравнивание подзаголовка",
 h2_bold: "Жирность подзаголовка",
 section_new_page: "Раздел не начат с новой страницы",
 title_page_font: "Шрифт на титульном листе",
 title_page_font_size: "Размер шрифта на титульном листе",
 title_page_alignment: "Выравнивание на титульном листе",
 title_page_indent: "Отступ на титульном листе",
 title_page_case: "Регистр текста на титульном листе",
 title_page_spacing: "Интервалы на титульном листе",
 title_page_city_year: "Город и год на титульном листе",
 title_page_city_year_missing: "Отсутствует город и год",
 title_page_page_number: "Номер страницы на титульном листе",
 title_page_order: "Порядок элементов титульного листа",
 title_page_block_missing: "Отсутствует блок на титульном листе",
 bibliography_format: "Формат библиографии",
 bibliography_reference: "Ссылка на источник",
 bibliography_heading: "Заголовок списка литературы",
 bibliography_heading_missing: "Отсутствует заголовок списка литературы",
 bibliography_wrong_numbering: "Нумерация в списке литературы",
 image_caption: "Подпись к рисунку",
 caption_period: "Точка в подписи",
 caption_alignment: "Выравнивание подписи",
 table_caption: "Заголовок таблицы",
 list_indent: "Отступ списка",
 list_spacing: "Интервал в элементе списка",
 list_line_spacing: "Интервал в списке",
 page_numbers: "Номера страниц",
 page_numbers_missing: "Нумерация страниц отсутствует",
 page_numbers_position: "Позиция номеров страниц",
 page_numbers_alignment: "Выравнивание номеров страниц",
 page_numbers_start: "Начало нумерации страниц",
 page_numbers_font: "Шрифт номеров страниц",
 page_numbers_size: "Размер номеров страниц",
 text_underline: "Подчёркивание в тексте",
 text_color: "Цвет текста",
 text_spacing: "Межсимвольный интервал",
 text_font: "Нестандартный шрифт в тексте",
 text_size: "Нестандартный размер шрифта в тексте",
 toc_wrong_indent: "Отступ в оглавлении",
 surname_wrong_order_in_text: "Порядок фамилии и инициалов",
 surname_wrong_initials_spacing: "Пробел между инициалами",
 surname_wrong_order_in_list: "Порядок фамилии в списке литературы",
 ordinal_no_suffix: "Порядковое числительное без окончания",
 appendix_new_page: "Приложение не начато с новой страницы",
 appendix_header_alignment: "Выравнивание заголовка приложения",
 appendix_header_missing: "Отсутствует заголовок приложений",
 appendix_order: "Порядок приложений",
 numbering_missing: "Отсутствует нумерация рисунка/таблицы",
 numbering_format: "Формат нумерации рисунка/таблицы",
 table_missing_number: "Таблица без номера",
 table_wrong_number_format: "Неверный формат номера таблицы",
 table_numbering_gap: "Нарушена последовательность нумерации таблиц",
 image_missing_number: "Рисунок без номера",
 image_number: "Рисунок без номера",
 image_caption_format: "Неверный формат подписи к рисунку",
 image_caption_dot: "Точка в конце подписи к рисунку",
 image_alignment: "Выравнивание подписи к рисунку",
 formula_missing_number: "Формула без номера",
 formula_wrong_number_format: "Неверный формат номера формулы",
 table_numbering_sequence: "Нарушена последовательность нумерации таблиц",
};

const VALIDATOR_LABELS: Record<string, string> = {
 StructureValidator: "Структура документа",
 FontValidator: "Шрифты",
 ParagraphValidator: "Абзацы",
 HeadingValidator: "Заголовки",
 TableValidator: "Таблицы",
 ImageValidator: "Рисунки и иллюстрации",
 BibliographyValidator: "Список литературы",
 PageBreakValidator: "Разрывы страниц",
 HeaderFooterValidator: "Колонтитулы",
 AdvancedFormatValidator: "Форматирование текста",
 AppendixValidator: "Приложения",
 SpellingValidator: "Орфография",
 MarginValidator: "Поля страницы",
};

const severityToneClasses: Record<IssueSeverity, string> = {
 critical: "border-red-500/25 bg-red-500/10 text-red-600 dark:text-red-300",
 error: "border-red-500/25 bg-red-500/10 text-red-600 dark:text-red-300",
 warning: "border-amber-500/25 bg-amber-500/10 text-amber-600 dark:text-amber-300",
 info: "border-sky-500/25 bg-sky-500/10 text-sky-600 dark:text-sky-300",
};

const severityDotClasses: Record<IssueSeverity, string> = {
 critical: "bg-red-400",
 error: "bg-red-400",
 warning: "bg-amber-400",
 info: "bg-sky-400",
};

const gradeToneClasses: Record<DocumentGrade["tone"], string> = {
 success: "border-emerald-500/20 bg-emerald-500/5",
 warning: "border-amber-500/20 bg-amber-500/5",
 danger: "border-red-500/20 bg-red-500/5",
};

const readinessBadgeClassByStatus: Record<string, string> = {
 ready: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
 almost_ready: "bg-sky-500/15 text-sky-700 dark:text-sky-300",
 needs_revision: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
 unknown: "bg-muted text-muted-foreground",
};

const readinessLabelByStatus: Record<string, string> = {
 ready: "Готово к сдаче",
 almost_ready: "Почти готово",
 needs_revision: "Нужна доработка",
 unknown: "Оценка недоступна",
};

type SeverityFilter = "all" | "critical" | "warning" | "info" | "autofixable";

const severityFilterOptions: Array<{ id: SeverityFilter; label: string; icon?: ReactNode }> = [
 { id: "all", label: "Все", icon: <ListFilter className="size-3.5" /> },
 { id: "critical", label: "Критические", icon: <ShieldAlert className="size-3.5" /> },
 { id: "warning", label: "Средние", icon: <AlertTriangle className="size-3.5" /> },
 { id: "info", label: "Низкие", icon: <BookOpenCheck className="size-3.5" /> },
 { id: "autofixable", label: "Авто", icon: <Sparkles className="size-3.5" /> },
];

const AnimatedNumber: FC<{ value: number }> = ({ value }) => {
 const [displayValue, setDisplayValue] = useState(0);

 useEffect(() => {
  let frameId = 0;
  let currentValue = 0;
  const nextStep = Math.max(1, Math.ceil(value / 20));

  const animate = (): void => {
   currentValue += nextStep;
   if (currentValue >= value) {
    setDisplayValue(value);
    return;
   }
   setDisplayValue(currentValue);
   frameId = window.requestAnimationFrame(animate);
  };

  setDisplayValue(0);
  frameId = window.requestAnimationFrame(animate);

  return () => window.cancelAnimationFrame(frameId);
 }, [value]);

 return <>{displayValue}</>;
};

const normalizeIssueSeverity = (severity?: string): IssueSeverity => {
 switch (severity) {
  case "critical":
   return "critical";
  case "error":
  case "high":
   return "error";
  case "warning":
  case "medium":
   return "warning";
  case "info":
  case "low":
  default:
   return "info";
 }
};

const normalizeIssueCategory = (category?: string): IssueCategory => {
 const safeCategory = String(category || "other") as IssueCategory;
 const allowedCategories: IssueCategory[] = [
  "font",
  "margins",
  "spacing",
  "pagination",
  "headings",
  "structure",
  "bibliography",
  "tables",
  "images",
  "formulas",
  "typography",
  "formatting",
  "other",
 ];

 return allowedCategories.includes(safeCategory) ? safeCategory : "other";
};

const categoryFromBackendType = (type?: string): IssueCategory => {
 if (!type) return "other";
 const t = type.toLowerCase();
 if (t.includes("font")) return "font";
 if (t.includes("margin")) return "margins";
 if (t.includes("spacing") || t.includes("interval") || t.includes("line_spacing")) return "spacing";
 if (t.includes("page_num") || t.includes("pagination")) return "pagination";
 if (t.includes("heading") || t.includes("title_page") || t.includes("chapter")) return "headings";
 if (t.includes("structure") || t.includes("section") || t.includes("toc")) return "structure";
 if (t.includes("biblio") || t.includes("references") || t.includes("sources")) return "bibliography";
 if (t.includes("table")) return "tables";
 if (t.includes("image") || t.includes("figure")) return "images";
 if (t.includes("formula") || t.includes("equation")) return "formulas";
 if (t.includes("typography") || t.includes("quotes") || t.includes("dash")) return "typography";
 if (t.includes("format")) return "formatting";
 return "other";
};

const getSeverityLabel = (severity: string): string => {
 switch (severity) {
  case "critical":
  case "error":
  case "high":
   return "Критическая";
  case "warning":
  case "medium":
   return "Средняя";
  case "info":
  case "low":
  default:
   return "Низкая";
 }
};

const getPluralPlaces = (count: number): string => {
 if (count === 1) {
  return "место";
 }
 if (count < 5) {
  return "места";
 }
 return "мест";
};

const getPluralIssues = (count: number): string => {
 const mod10 = count % 10;
 const mod100 = count % 100;
 if (mod10 === 1 && mod100 !== 11) return "замечание";
 if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) return "замечания";
 return "замечаний";
};

const buildCorrectedFileName = (fileName: string): string => {
 const lastDotIndex = fileName.lastIndexOf(".");
 if (lastDotIndex === -1) {
  return fileName + "_corrected";
 }

 return fileName.slice(0, lastDotIndex) + "_corrected" + fileName.slice(lastDotIndex);
};

const extractIssues = (report?: ReportPayload | null): ValidationIssue[] => {
 if (!report) {
  return [];
 }

 // ── Priority 1: validators list (ValidationEngine format) ──
 // Each issue is attributed to a specific validator; use translated validator name as rule_name
 // so that the CategoryBreakdown sidebar groups by validator.
 if (Array.isArray(report.validators) && report.validators.length > 0) {
  const collected: ValidationIssue[] = [];
  report.validators.forEach((validator) => {
   const vLabel =
    VALIDATOR_LABELS[validator.validator_name] || validator.validator_name || "Прочее";
   const issues = Array.isArray(validator.issues) ? validator.issues : [];
   issues.forEach((issue, idx) => {
    collected.push({
     id: issue.id || `val-${validator.validator_name}-${idx}`,
     rule_id: typeof issue.rule_id === "number" ? issue.rule_id : idx,
     rule_name: vLabel,
     category: normalizeIssueCategory(issue.category || categoryFromBackendType(issue.type)),
     severity: normalizeIssueSeverity(issue.severity),
     description: issue.description || issue.message || "Проблема форматирования",
     location: issue.location || "Документ",
     can_autocorrect: Boolean(issue.can_autocorrect || issue.auto_fixable),
     autocorrect_status: undefined,
     suggestion: issue.suggestion,
     expected: issue.expected,
     actual: issue.actual,
    });
   });
  });
  if (collected.length > 0) return collected;
 }

 // ── Priority 2: issues_by_severity (ValidationEngine flat format) ──
 if (report.issues_by_severity) {
  const collected: ValidationIssue[] = [];
  const bySev = report.issues_by_severity;
  (["critical", "error", "warning", "info"] as const).forEach((sev) => {
   (bySev[sev] ?? []).forEach((issue, idx) => {
    collected.push({
     id: issue.id || `bysev-${sev}-${idx}`,
     rule_id: typeof issue.rule_id === "number" ? issue.rule_id : idx,
     rule_name: issue.rule_name || "Прочее",
     category: normalizeIssueCategory(issue.category || categoryFromBackendType(issue.type)),
     severity: normalizeIssueSeverity(sev),
     description: issue.description || issue.message || "Проблема форматирования",
     location: issue.location || "Документ",
     can_autocorrect: Boolean(issue.can_autocorrect || issue.auto_fixable),
     autocorrect_status: undefined,
     suggestion: issue.suggestion,
     expected: issue.expected,
     actual: issue.actual,
    });
   });
  });
  if (collected.length > 0) return collected;
 }

 // Prefer rules_results — it provides real rule_name attribution
 const rulesResults = report.check_results?.rules_results;
 if (Array.isArray(rulesResults) && rulesResults.length > 0) {
  const collected: ValidationIssue[] = [];
  rulesResults.forEach((rule, ruleIndex) => {
   const ruleName = rule.rule_name || "Правило " + (ruleIndex + 1);
   const ruleId = typeof rule.rule_id === "number" ? rule.rule_id : ruleIndex;
   const issues = Array.isArray(rule.issues) ? rule.issues : [];
   issues.forEach((issue, issueIndex) => {
    const typedIssue = issue as BackendIssueLike;
    const normalizedLocations = Array.isArray(typedIssue.locations)
     ? typedIssue.locations.filter((location): location is string => Boolean(location))
     : undefined;
    collected.push({
     id: typedIssue.id || "rule-" + ruleId + "-" + issueIndex,
     rule_id: ruleId,
     rule_name: ruleName,
     category: normalizeIssueCategory(
      typedIssue.category || categoryFromBackendType(typedIssue.type),
     ),
     severity: normalizeIssueSeverity(typedIssue.severity),
     description:
      typedIssue.description ||
      typedIssue.message ||
      ruleName ||
      "Проблема форматирования",
    location: typedIssue.location || normalizedLocations?.[0] || "Документ",
    locations: normalizedLocations,
    occurrences_count: typeof typedIssue.occurrences_count === "number"
     ? typedIssue.occurrences_count
     : undefined,
     can_autocorrect: Boolean(typedIssue.can_autocorrect || typedIssue.auto_fixable),
     autocorrect_exhausted: Boolean(typedIssue.autocorrect_exhausted),
     suggestion: typedIssue.suggestion,
     expected: typedIssue.expected,
     actual: typedIssue.actual,
    });
   });
  });
  if (collected.length > 0) return collected;
 }

 if (Array.isArray(report.issues)) {
  return report.issues;
 }

 if (Array.isArray(report.check_results?.issues)) {
  return report.check_results.issues.map((issue: BackendIssueLike, index) => ({
   id: issue.id || "check-issue-" + index,
   rule_id: typeof issue.rule_id === "number" ? issue.rule_id : index,
   rule_name: issue.rule_name || issue.description || issue.message || "Правило " + (index + 1),
   category: normalizeIssueCategory(issue.category || categoryFromBackendType(issue.type)),
   severity: normalizeIssueSeverity(issue.severity),
   description: issue.description || issue.message || "Проблема форматирования",
   location: issue.location || "Документ",
   can_autocorrect: Boolean(issue.can_autocorrect || issue.auto_fixable),
   autocorrect_exhausted: Boolean((issue as BackendCheckIssue).autocorrect_exhausted),
   suggestion: issue.suggestion,
   expected: issue.expected,
   actual: issue.actual,
  }));
 }

 if (Array.isArray(report.validation_result?.issues)) {
  return report.validation_result.issues;
 }

 if (Array.isArray(report.errors)) {
  return report.errors.map((issue, index) => ({
   id: issue.id || "legacy-issue-" + index,
   rule_id: typeof issue.rule_id === "number" ? issue.rule_id : index,
   rule_name: issue.rule_name || issue.description || issue.message || "Правило " + (index + 1),
   category: normalizeIssueCategory(issue.category),
   severity: normalizeIssueSeverity(issue.severity),
   description: issue.description || issue.message || "Проблема форматирования",
   location: issue.location || "Документ",
   can_autocorrect: Boolean(issue.can_autocorrect),
   suggestion: issue.suggestion,
  }));
 }

 return [];
};

const groupIssues = (issues: ValidationIssue[]): GroupedIssue[] => {
 const issueMap = new Map<string, GroupedIssue>();

 issues.forEach((issue) => {
  const anyIssue = issue as ValidationIssue & {
   expected?: string;
   actual?: string;
  locations?: string[];
  occurrences_count?: number;
  };
  // Группируем по типу правила + серьёзности, игнорируя per-paragraph описания.
  // Так 50 абзацев с одним нарушением шрифта → 1 строка, а не 50.
  const key = (anyIssue.rule_name || issue.description || "") + "|" + issue.severity;
  const existing = issueMap.get(key);
  const providedLocations = Array.isArray(anyIssue.locations)
  ? anyIssue.locations.filter((location): location is string => Boolean(location))
  : [];
  const mergedLocations = Array.from(
  new Set([
   ...providedLocations,
   ...(issue.location ? [issue.location] : []),
  ]),
  );
  const providedCount =
  typeof anyIssue.occurrences_count === "number" && anyIssue.occurrences_count > 0
   ? anyIssue.occurrences_count
   : (providedLocations.length > 0 ? providedLocations.length : 1);

  if (existing) {
    existing.count += providedCount;
    mergedLocations.forEach((location) => {
     if (!existing.locations.includes(location)) {
      existing.locations.push(location);
     }
    });
    return;
  }

  issueMap.set(key, {
   ...issue,
   expected: anyIssue.expected,
   actual: anyIssue.actual,
    count: providedCount,
    locations: mergedLocations,
  });
 });

 const weightBySeverity: Record<IssueSeverity, number> = {
  critical: 0,
  error: 0,
  warning: 1,
  info: 2,
 };

 return Array.from(issueMap.values()).sort((left, right) => {
  const leftWeight = weightBySeverity[left.severity];
  const rightWeight = weightBySeverity[right.severity];

     if (leftWeight !== rightWeight) {
   return leftWeight - rightWeight;
  }

  return right.count - left.count;
 });
};

const getDocumentGrade = (
 totalIssues: number,
 highSeverityCount: number,
 mediumSeverityCount: number,
): DocumentGrade => {
 if (totalIssues === 0) {
  return {
   label: "Отлично",
   tone: "success",
   score: 5,
   description: "Критичных замечаний не найдено.",
  };
 }

 if (highSeverityCount <= 1 && mediumSeverityCount <= 1) {
  return {
   label: "Хорошо",
   tone: "success",
   score: 4,
   description: "Есть точечные отклонения, но документ выглядит устойчиво.",
  };
 }

 if (highSeverityCount <= 2) {
  return {
   label: "Нужна доработка",
   tone: "warning",
   score: 3,
   description: "Документ требует правок перед финальной сдачей.",
  };
 }

 return {
  label: "Критично",
  tone: "danger",
  score: 2,
  description: "Нарушений слишком много, документу нужна серьёзная переработка.",
 };
};

const getPostCorrectionGrade = (
 remainingIssues: number,
 remainingAutofixableTypes: number,
): DocumentGrade => {
 if (remainingIssues <= 0) {
  return {
   label: "Отлично",
   tone: "success",
   score: 5,
   description: "Автокоррекция сняла все найденные проблемы.",
  };
 }

 if (remainingIssues <= 3) {
  return {
   label: "Хорошо",
   tone: "success",
   score: 4,
   description: "После автокоррекции остались только единичные замечания.",
  };
 }

 if (remainingIssues <= 8) {
  return {
   label: "Почти готово",
   tone: "warning",
   score: 3,
   description: "Автокоррекция выполнена. Осталось несколько замечаний для ручной правки.",
  };
 }

 // Вместо «danger» используем нейтральный «warning»: автокоррекция сделала своё дело,
 // оставшиеся замечания — исключительно ручная работа, это нормально.
 const description =
  remainingAutofixableTypes > 0
   ? "Автокоррекция применена. Часть замечаний остаётся автоисправляемой в зависимости от контекста документа."
   : "Автокоррекция применена. Оставшиеся замечания требуют ручной доработки.";

 return {
  label: "Автокоррекция применена",
  tone: "warning",
  score: 3,
  description,
 };
};

const getGradeFromScore = (score: number): DocumentGrade["tone"] => {
 if (score >= 4.5) return "success";
 if (score >= 3.5) return "success";
 if (score >= 2.5) return "warning";
 return "danger";
};

const StatsCard: FC<StatsCardProps> = ({ value, title, subtitle, icon, toneClassName }) => {
 return (
  <motion.div initial="hidden" animate="show" variants={fadeUp}>
   <Card className={cn("h-full rounded-2xl shadow-none", toneClassName)}>
    <CardContent className="flex h-full items-start justify-between gap-4 p-6">
     <div className="space-y-2">
      <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-muted-foreground">
       {title}
      </p>
      <p className="text-4xl font-semibold tracking-[-0.05em] text-foreground">
       <AnimatedNumber value={value} />
      </p>
      {subtitle ? <p className="text-sm text-muted-foreground">{subtitle}</p> : null}
     </div>
     <div className="flex size-12 items-center justify-center rounded-2xl border border-border bg-[rgba(28,28,28,0.03)] text-muted-foreground">
      {icon}
     </div>
    </CardContent>
   </Card>
  </motion.div>
 );
};

const IssueItem: FC<IssueItemProps> = ({ issue }) => {
 const [expanded, setExpanded] = useState(false);
 const hasExtra =
  Boolean(issue.suggestion) ||
  Boolean(issue.expected) ||
  Boolean(issue.actual) ||
  (issue.locations && issue.locations.length > 0);

 return (
  <div className="rounded-2xl border border-border bg-[rgba(28,28,28,0.03)] transition-colors hover:border-border hover:bg-accent/35">
   <button
    type="button"
     onClick={() => setExpanded((previous) => !previous)}
    className="flex w-full items-start gap-4 px-4 py-4 text-left md:px-5"
   >
    <span
     className={cn(
      "mt-1.5 size-2 shrink-0 rounded-full",
      severityDotClasses[issue.severity],
     )}
    />

    <div className="min-w-0 flex-1 space-y-3">
     <p className="text-sm font-semibold leading-relaxed text-foreground md:text-base">
      {issue.description}
     </p>

     <div className="flex flex-wrap gap-2">
      <Badge
       variant="outline"
       className={cn("rounded-full", severityToneClasses[issue.severity])}
      >
       {getSeverityLabel(issue.severity)}
      </Badge>
      {issue.rule_name ? (
       <Badge variant="outline" className="rounded-full text-muted-foreground">
        {issue.rule_name}
       </Badge>
      ) : null}
      <Badge variant="outline" className="rounded-full text-muted-foreground">
       {issue.count} {getPluralPlaces(issue.count)}
      </Badge>
      {issue.autocorrect_exhausted ? (
       <Badge variant="outline" className="rounded-full border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-300">
        Требует ручной правки
       </Badge>
      ) : issue.can_autocorrect ? (
       <Badge className="rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-300">
        <Sparkles className="mr-1 size-3.5" />
        Авто
       </Badge>
      ) : null}
     </div>
    </div>

    <ChevronDown
     className={cn(
      "mt-1 size-4 shrink-0 text-muted-foreground transition-transform",
      expanded && "rotate-180",
     )}
    />
   </button>

   {expanded && hasExtra ? (
    <div className="px-4 pb-4 md:px-5 md:pb-5">
     <div className="ml-6 space-y-3">
      {issue.suggestion ? (
       <div className="rounded-2xl border border-border bg-card p-4">
        <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-muted-foreground">
         Рекомендация
        </p>
        <p className="mt-2 text-sm leading-6 text-foreground">{issue.suggestion}</p>
       </div>
      ) : null}
      {issue.expected || issue.actual ? (
       <div className="grid gap-3 sm:grid-cols-2">
        {issue.actual ? (
         <div className="rounded-2xl border border-red-500/20 bg-red-500/5 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-red-600 dark:text-red-400">
           Найдено
          </p>
          <p className="mt-2 break-words text-sm font-medium text-foreground">
           {issue.actual}
          </p>
         </div>
        ) : null}
        {issue.expected ? (
         <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/5 p-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-emerald-700 dark:text-emerald-300">
           Ожидается
          </p>
          <p className="mt-2 break-words text-sm font-medium text-foreground">
           {issue.expected}
          </p>
         </div>
        ) : null}
       </div>
      ) : null}
      {issue.locations.length > 0 ? (
       <div className="rounded-2xl border border-border bg-card p-4">
        <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-muted-foreground">
         Расположение
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
         {issue.locations.slice(0, 48).map((location) => (
          <Badge
           key={location}
           variant="outline"
           className="rounded-full text-muted-foreground"
          >
           {location}
          </Badge>
         ))}
         {issue.locations.length > 48 ? (
          <Badge variant="outline" className="rounded-full text-muted-foreground">
           +{issue.locations.length - 48}
          </Badge>
         ) : null}
        </div>
       </div>
      ) : null}
     </div>
    </div>
   ) : null}
  </div>
 );
};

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
 const delta = Math.max(0, initialCount - currentCount);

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
     {fallbackApplied ? "= без изм." : `− ${delta}`}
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

const CategoryBreakdown: FC<{
 categoriesMap: Map<string, { total: number; fixable: number; critical: number; warning: number }>;
 activeCategory: string | null;
 onToggle: (category: string | null) => void;
}> = ({ categoriesMap, activeCategory, onToggle }) => {
 const entries = Array.from(categoriesMap.entries());
 if (entries.length === 0) return null;
 const max = Math.max(1, ...entries.map(([, v]) => v.total));

 return (
  <Card className="rounded-2xl border-border bg-card shadow-none">
   <CardHeader className="p-6 pb-4 md:p-8 md:pb-5">
    <CardTitle className="text-2xl tracking-[-0.04em]">По категориям</CardTitle>
   </CardHeader>
   <CardContent className="space-y-3 p-6 pt-0 md:p-8 md:pt-0">
    {entries.map(([name, stats]) => {
     const pct = Math.round((stats.total / max) * 100);
     const isActive = activeCategory === name;
     return (
      <button
       key={name}
       type="button"
       onClick={() => onToggle(isActive ? null : name)}
       className={cn(
        "group flex w-full flex-col gap-2 rounded-2xl border px-4 py-3 text-left transition-colors",
        isActive
         ? "border-foreground/30 bg-accent/50"
         : "border-border bg-[rgba(28,28,28,0.03)] hover:border-foreground/20 hover:bg-accent/30",
       )}
      >
       <div className="flex items-center justify-between gap-3">
        <span className="truncate text-sm font-medium text-foreground">{name}</span>
        <div className="flex shrink-0 items-center gap-2">
         {stats.fixable > 0 ? (
          <Badge className="rounded-full bg-emerald-500/15 px-2 text-[10px] text-emerald-600 dark:text-emerald-300">
           <Sparkles className="mr-1 size-3" />
           {stats.fixable}
          </Badge>
         ) : null}
         {stats.critical > 0 ? (
          <Badge
           variant="outline"
           className="rounded-full border-red-500/25 bg-red-500/10 px-2 text-[10px] text-red-600 dark:text-red-300"
          >
           {stats.critical}
          </Badge>
         ) : null}
         <span className="min-w-[2ch] text-sm font-semibold text-foreground">
          {stats.total}
         </span>
        </div>
       </div>
       <div className="h-1.5 overflow-hidden rounded-full bg-muted">
        <motion.div
         initial={{ width: 0 }}
         animate={{ width: pct + "%" }}
         transition={{ duration: 0.5, ease: "easeOut" }}
         className={cn(
          "h-full rounded-full",
          stats.critical > 0
           ? "bg-red-400/80"
           : stats.warning > 0
            ? "bg-amber-400/80"
            : "bg-sky-400/80",
         )}
        />
       </div>
      </button>
     );
    })}
   </CardContent>
  </Card>
 );
};

/** Shows per-validator pass/fail status from the `validators` list returned by the backend. */
const ValidatorSummary: FC<{
 validators: ReportPayload["validators"];
}> = ({ validators }) => {
 if (!Array.isArray(validators) || validators.length === 0) return null;

 return (
  <Card className="rounded-2xl border-border bg-card shadow-none">
   <CardHeader className="p-6 pb-4 md:p-8 md:pb-5">
    <CardTitle className="text-2xl tracking-[-0.04em]">Валидаторы</CardTitle>
   </CardHeader>
   <CardContent className="space-y-2 p-6 pt-0 md:p-8 md:pt-0">
    {validators.map((v) => {
     const label = VALIDATOR_LABELS[v.validator_name] || v.validator_name;
     const issueCount = Array.isArray(v.issues) ? v.issues.length : 0;
     return (
      <div
       key={v.validator_name}
       className="flex items-center justify-between gap-3 rounded-2xl border border-border bg-[rgba(28,28,28,0.03)] px-4 py-2.5"
      >
       <div className="flex min-w-0 items-center gap-2.5">
        <span
         className={cn(
          "size-2 shrink-0 rounded-full",
          v.passed ? "bg-emerald-400" : "bg-red-400",
         )}
        />
        <span className="truncate text-sm text-foreground">{label}</span>
       </div>
       {issueCount > 0 ? (
        <Badge
         variant="outline"
         className={cn(
          "shrink-0 rounded-full text-[10px]",
          v.passed
           ? "border-sky-500/25 bg-sky-500/10 text-sky-600 dark:text-sky-300"
           : "border-red-500/25 bg-red-500/10 text-red-600 dark:text-red-300",
         )}
        >
         {issueCount}
        </Badge>
       ) : (
        <Badge
         variant="outline"
         className="shrink-0 rounded-full border-emerald-500/25 bg-emerald-500/10 text-[10px] text-emerald-600 dark:text-emerald-300"
        >
         OK
        </Badge>
       )}
      </div>
     );
    })}
   </CardContent>
  </Card>
 );
};

const ReportPage: FC<ReportPageProps> = ({ className = "" }) => {
 const location = useLocation() as { state?: LocationState };
 const navigate = useNavigate();
 const {
  reportData,
  fileName = "Документ",
  profileName = "Профиль",
 } = (location.state || {}) as Partial<LocationState>;

 const [currentReport, setCurrentReport] = useState<ReportPayload | null>(reportData ?? null);
 const [isCorrecting, setIsCorrecting] = useState(false);
 const [isDownloading, setIsDownloading] = useState(false);
 const [correctionError, setCorrectionError] = useState<string | null>(null);
 const [downloadError, setDownloadError] = useState<string | null>(null);
 const [searchQuery, setSearchQuery] = useState("");
 const [severityFilter, setSeverityFilter] = useState<SeverityFilter>("all");
 const [activeCategory, setActiveCategory] = useState<string | null>(null);

 useEffect(() => {
  setCurrentReport(reportData ?? null);
 }, [reportData]);

 const handleGoBack = useCallback(() => {
  navigate("/");
 }, [navigate]);

 const handleDownload = useCallback(async (): Promise<void> => {
  const correctedFilePath =
   currentReport?.corrected_file_path || currentReport?.corrected_document_url;

     if (!correctedFilePath) {
   return;
  }

  setIsDownloading(true);
  setDownloadError(null);

  try {
   const accessToken = localStorage.getItem("access_token") || undefined;
   const blob = await documentsApi.downloadCorrected(correctedFilePath, accessToken);
   const url = window.URL.createObjectURL(blob);
   const link = document.createElement("a");
   link.href = url;
   link.download = buildCorrectedFileName(fileName);
   document.body.appendChild(link);
   link.click();
   window.URL.revokeObjectURL(url);
   document.body.removeChild(link);
  } catch (error) {
   setDownloadError(getApiErrorMessage(error, "Не удалось скачать исправленный файл"));
  } finally {
   setIsDownloading(false);
  }
 }, [currentReport, fileName]);

 const handleExportJson = useCallback((): void => {
 if (!currentReport) return;
  try {
   const payload = JSON.stringify(
    { fileName, profileName, ...currentReport },
    null,
    2,
   );
   const blob = new Blob([payload], { type: "application/json;charset=utf-8" });
   const url = window.URL.createObjectURL(blob);
   const link = document.createElement("a");
   link.href = url;
   const baseName = fileName.replace(/\.[^.]+$/, "") || "cursa_report";
   link.download = baseName + "_report.json";
   document.body.appendChild(link);
   link.click();
   window.URL.revokeObjectURL(url);
   document.body.removeChild(link);
  } catch (error) {
   setDownloadError(getApiErrorMessage(error, "Не удалось сохранить JSON-отчёт"));
  }
 }, [currentReport, fileName, profileName]);

 const handleAutocorrect = useCallback(async (): Promise<void> => {
  const documentToken = currentReport?.document_token;

 if (!documentToken) {
   setCorrectionError(
    "Не найдена сессия документа для автокоррекции. Повторите проверку документа заново.",
   );
   return;
  }

  setIsCorrecting(true);
  setCorrectionError(null);
  setDownloadError(null);

  try {
   const accessToken = localStorage.getItem("access_token") || undefined;
   const correctionResult = await documentsApi.autocorrect(documentToken, fileName, accessToken);

   setCurrentReport((previousReport) => {
     if (!previousReport) {
     return previousReport;
    }

    return {
     ...previousReport,
     corrected_file_path:
      correctionResult.corrected_file_path ||
      correctionResult.corrected_path ||
      correctionResult.filename,
     original_preview_path:
      correctionResult.original_preview_path || previousReport.original_preview_path,
     document_token: undefined,
     correction_success: correctionResult.success,
     check_results: correctionResult.check_results ?? previousReport.check_results,
     improvement: correctionResult.improvement,
     report: correctionResult.report,
     quality_gate_passed: correctionResult.quality_gate_passed,
    quality_gate_passed_raw: correctionResult.quality_gate_passed_raw,
    degradation_detected: correctionResult.degradation_detected,
    degradation_reason: correctionResult.degradation_reason,
     quality_metrics: correctionResult.quality_metrics,
    warnings: correctionResult.warnings,
     graduation_ready: correctionResult.graduation_ready,
     graduation_readiness: correctionResult.graduation_readiness,
    };
   });
  } catch (error) {
   setCorrectionError(getApiErrorMessage(error, "Не удалось автоматически исправить документ"));
  } finally {
   setIsCorrecting(false);
  }
 }, [currentReport, fileName]);

 const initialIssues = useMemo(() => extractIssues(reportData ?? null), [reportData]);
 const issues = useMemo(() => extractIssues(currentReport), [currentReport]);
 const groupedIssues = useMemo(() => groupIssues(issues), [issues]);
 const initialGroupedIssues = useMemo(() => groupIssues(initialIssues), [initialIssues]);

 // Build category breakdown using the same unit as totals: grouped issue types.
 const categoriesMap = useMemo(() => {
  const map = new Map<
   string,
   { total: number; fixable: number; critical: number; warning: number }
  >();
  groupedIssues.forEach((issue) => {
   const name = issue.rule_name || "Прочее";
   const entry = map.get(name) || { total: 0, fixable: 0, critical: 0, warning: 0 };
   entry.total += 1;
   if (issue.can_autocorrect) entry.fixable += 1;
   if (issue.severity === "critical" || issue.severity === "error") entry.critical += 1;
   if (issue.severity === "warning") entry.warning += 1;
   map.set(name, entry);
  });
  return new Map(
   Array.from(map.entries()).sort((a, b) => b[1].total - a[1].total),
  );
 }, [groupedIssues]);

 const filteredGroupedIssues = useMemo(() => {
  const normalizedQuery = searchQuery.trim().toLowerCase();
  return groupedIssues.filter((issue) => {
   if (severityFilter === "critical") {
          if (issue.severity !== "critical" && issue.severity !== "error") return false;
   } else if (severityFilter === "warning") {
          if (issue.severity !== "warning") return false;
   } else if (severityFilter === "info") {
          if (issue.severity !== "info") return false;
   } else if (severityFilter === "autofixable") {
          if (!issue.can_autocorrect) return false;
   }
      if (activeCategory && issue.rule_name !== activeCategory) return false;
   if (normalizedQuery) {
    const haystack = [
     issue.description || "",
     issue.rule_name || "",
     issue.locations.join(" "),
     issue.suggestion || "",
     issue.expected || "",
     issue.actual || "",
    ]
     .join(" ")
     .toLowerCase();
     if (!haystack.includes(normalizedQuery)) return false;
   }
   return true;
  });
 }, [groupedIssues, searchQuery, severityFilter, activeCategory]);

 const correctedFilePath =
  currentReport?.corrected_file_path || currentReport?.corrected_document_url || null;
 const canStartAutocorrect = Boolean(currentReport?.document_token) && !correctedFilePath;
 const initialAutocorrectableTypesCount = initialGroupedIssues.filter(
  (issue) => issue.can_autocorrect,
 ).length;
 const remainingAutocorrectableTypesCount = groupedIssues.filter(
  (issue) => issue.can_autocorrect,
 ).length;
 const autocorrectableIssuesCount = groupedIssues.filter((issue) => issue.can_autocorrect).length;
 const correctionSummary = currentReport?.report;
 const improvementSummary = currentReport?.improvement;
 const qualityMetrics = currentReport?.quality_metrics;
 const graduationReadiness = currentReport?.graduation_readiness;
 const qualityGatePassed = currentReport?.quality_gate_passed;
 const qualityGatePassedRaw = currentReport?.quality_gate_passed_raw;
 const degradationDetected = Boolean(currentReport?.degradation_detected);
 const degradationReason = currentReport?.degradation_reason;
 const backendWarnings = currentReport?.warnings ?? [];
 const readinessStatus = graduationReadiness?.status || "unknown";
 const readinessLabel = readinessLabelByStatus[readinessStatus] || readinessLabelByStatus.unknown;
 const readinessBadgeClass =
  readinessBadgeClassByStatus[readinessStatus] || readinessBadgeClassByStatus.unknown;
 const completionPercentage =
  qualityMetrics?.completion_percentage ??
  currentReport?.check_results?.completion_percentage ??
  currentReport?.validation_result?.completion_percentage;
 const fallbackApplied = Boolean(qualityMetrics?.fallback_applied);
 const autofixableBefore = initialAutocorrectableTypesCount;
 const autofixableAfter = remainingAutocorrectableTypesCount;
 // Берём значение с бэкенда: оно считается ДО переклассификации остатков как "ручные",
 // поэтому отражает реально исправленные типы. Локальное (before - after) ошибочно
 // завышает результат, т.к. после переклассификации after = 0.
 const autofixableFixed =
  qualityMetrics?.autofixable_fixed ?? Math.max(0, autofixableBefore - autofixableAfter);
 const attemptedAfterTotalIssues = qualityMetrics?.attempted_after_total_issues;
 const attemptsCount = qualityMetrics?.attempts?.length ?? 0;
 const correctionDiff = qualityMetrics?.correction_diff;
 const correctedRemainingIssues = improvementSummary?.after_total_issues;
 const initialHighSeverityCount = initialGroupedIssues.filter(
  (issue) => issue.severity === "critical" || issue.severity === "error",
 ).length;
 const initialMediumSeverityCount = initialGroupedIssues.filter(
  (issue) => issue.severity === "warning",
 ).length;
 const highSeverityCount = groupedIssues.filter(
  (issue) => issue.severity === "critical" || issue.severity === "error",
 ).length;
 const mediumSeverityCount = groupedIssues.filter((issue) => issue.severity === "warning").length;
 const lowSeverityCount = groupedIssues.filter((issue) => issue.severity === "info").length;

 const backendScore100 =
  currentReport?.check_results?.score_100 ?? currentReport?.score_100 ?? null;
 const backendGrade = currentReport?.check_results?.grade ?? currentReport?.grade ?? null;
 const backendScore = currentReport?.check_results?.score ?? currentReport?.score ?? null;
 const analysisTimeMs = currentReport?.analysis_time_ms;
 const totalRules = currentReport?.check_results?.rules_results?.length;

 const initialGrade = useMemo(
  () =>
  getDocumentGrade(
   initialGroupedIssues.length,
   initialHighSeverityCount,
   initialMediumSeverityCount,
  ),
  [initialGroupedIssues.length, initialHighSeverityCount, initialMediumSeverityCount],
 );

 const activeGrade = useMemo(() => {
  if (typeof correctedRemainingIssues === "number") {
   return getPostCorrectionGrade(correctedRemainingIssues, remainingAutocorrectableTypesCount);
  }
  // Use backend score if available
  if (typeof backendScore === "number") {
   const tone = getGradeFromScore(backendScore);
   const label =
    tone === "success"
     ? backendScore >= 4.5
      ? "Отлично"
      : "Хорошо"
     : tone === "warning"
      ? "Нужна доработка"
      : "Критично";
   return {
    label,
    tone,
    score: Math.round(backendScore) as 1 | 2 | 3 | 4 | 5,
    description:
     tone === "success"
      ? "Документ близок к эталонному оформлению."
      : tone === "warning"
       ? "Документ требует правок перед финальной сдачей."
       : "Нарушений слишком много, документу нужна серьёзная переработка.",
   } as DocumentGrade;
  }
  return initialGrade;
 }, [correctedRemainingIssues, remainingAutocorrectableTypesCount, backendScore, initialGrade]);

 // Считаем уникальные ТИПЫ нарушений — не экземпляры по абзацам.
 const primaryIssuesCount = groupedIssues.length;
 const primaryIssuesTitle = improvementSummary ? "Типов проблем осталось" : "Типов нарушений";
 const primaryIssuesSubtitle = improvementSummary
  ? "До исправления: " + initialGroupedIssues.length + " типов"
  : undefined;

 const resolvedProfileName =
  currentReport?.check_results?.profile?.name ||
  currentReport?.profile_name ||
  profileName;

 if (!currentReport) {
  return (
   <div
    className={cn(
     "flex min-h-screen items-center justify-center bg-background px-4",
     className,
    )}
   >
    <Card className="w-full max-w-md rounded-2xl border-border shadow-none">
     <CardContent className="flex flex-col items-center gap-4 p-8 text-center">
      <div className="size-8 animate-spin rounded-full border-2 border-primary/20 border-t-primary" />
      <div className="space-y-2">
       <p className="text-lg font-semibold text-foreground">Загрузка отчета...</p>
       <p className="text-sm text-muted-foreground">
        Если переход был прерван, можно вернуться и запустить проверку ещё раз.
       </p>
      </div>
      <Button variant="outline" className="rounded-2xl" onClick={handleGoBack}>
       Вернуться
      </Button>
     </CardContent>
    </Card>
   </div>
  );
 }

 return (
  <div className={cn("min-h-screen bg-background", className)}>
   <div className="sticky top-0 z-20 border-b border-border bg-background/90">
    <div className="flex w-full items-center justify-between gap-3 px-4 py-3 md:px-6">
     <Button variant="ghost" className="rounded-2xl" onClick={handleGoBack}>
      <ArrowLeft className="size-4" />
      Назад
     </Button>

     <div className="flex items-center gap-1.5 select-none">
      <GameIconsAxolotl className="h-5 w-5 text-foreground/70" />
      <span className="text-sm font-semibold tracking-wide text-foreground/70">CURSA</span>
     </div>

     <Button
      variant="ghost"
      size="icon"
      className="rounded-2xl"
      aria-label="Распечатать"
      title="Распечатать"
      onClick={() => window.print()}
     >
      <Printer className="size-4" />
     </Button>
    </div>
   </div>

  <div className="@container/main flex w-full flex-col gap-4 px-4 py-4 md:gap-6 md:px-6 md:py-6">
    <motion.div initial="hidden" animate="show" variants={fadeUp}>
     <Card
      className={cn(
       "rounded-2xl border shadow-none",
       fallbackApplied ? "border-border bg-card" : gradeToneClasses[activeGrade.tone],
      )}
     >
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
         correctionDiff={correctionDiff}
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
     </Card>
    </motion.div>

    <div className="grid gap-4 sm:grid-cols-2">
     <StatsCard
      value={primaryIssuesCount}
      title={primaryIssuesTitle}
      subtitle={primaryIssuesSubtitle}
      icon={<ListFilter className="size-5" />}
      toneClassName="border-red-500/20 bg-red-500/5"
     />
     <StatsCard
      value={highSeverityCount}
      title="Критических"
      subtitle={"Средних: " + mediumSeverityCount + " · Низких: " + lowSeverityCount}
      icon={<ShieldAlert className="size-5" />}
      toneClassName="border-fuchsia-500/20 bg-fuchsia-500/5"
     />
    </div>

    {typeof completionPercentage === "number" ? (
     <motion.div initial="hidden" animate="show" variants={fadeUp}>
      <Card className="rounded-2xl border-border bg-card shadow-none">
       <CardContent className="p-6 md:p-8">
        <div className="mb-3 flex items-center justify-between gap-3">
         <div>
          <p className="text-sm font-semibold text-foreground">Соответствие требованиям</p>
          <p className="mt-0.5 text-xs text-muted-foreground">
           По требованиям ГОСТ 7.32-2017
          </p>
         </div>
         <span className={cn(
          "text-3xl font-semibold tracking-tight",
          completionPercentage >= 80
           ? "text-emerald-600 dark:text-emerald-400"
           : completionPercentage >= 60
            ? "text-amber-600 dark:text-amber-400"
            : "text-red-600 dark:text-red-400",
         )}>
          {Math.round(completionPercentage)}%
         </span>
        </div>
        <div className="h-2.5 overflow-hidden rounded-full bg-muted">
         <motion.div
          initial={{ width: 0 }}
          animate={{ width: completionPercentage + "%" }}
          transition={{ duration: 0.9, ease: "easeOut" }}
          className={cn(
           "h-full rounded-full",
           completionPercentage >= 80
            ? "bg-emerald-400"
            : completionPercentage >= 60
             ? "bg-amber-400"
             : "bg-red-400",
          )}
         />
        </div>
       </CardContent>
      </Card>
     </motion.div>
    ) : null}

    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
     <motion.div initial="hidden" animate="show" variants={fadeUp}>
      <Card className="rounded-2xl border-border bg-card shadow-none">
       <CardHeader className="gap-3 p-6 pb-4 md:p-8 md:pb-5">
        <div className="flex items-center justify-between gap-3">
         <CardTitle className="text-2xl tracking-[-0.04em]">Замечания</CardTitle>
         <div className="hidden items-center gap-1 rounded-full border border-border bg-[rgba(28,28,28,0.03)] px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-muted-foreground md:flex">
          <Filter className="size-3" />
          {filteredGroupedIssues.length} / {groupedIssues.length}
         </div>
        </div>
        {improvementSummary ? (
         <p className="text-sm text-muted-foreground">
           {remainingAutocorrectableTypesCount > 0
            ? "Автокоррекция уже применена. Часть замечаний всё ещё помечена как автоисправляемая, но результат зависит от контекста документа; проверьте исправленный файл и доведите вручную."
            : "Автокоррекция уже применена. Оставшиеся замечания нужно исправить вручную — скачайте документ и доработайте его."}
         </p>
        ) : null}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
         <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
           value={searchQuery}
           onChange={(event) => setSearchQuery(event.target.value)}
           placeholder="Поиск по описанию, правилу или месту"
           className="h-10 rounded-xl border-border bg-card pl-9 pr-9"
          />
          {searchQuery ? (
           <button
            type="button"
            onClick={() => setSearchQuery("")}
            aria-label="Очистить поиск"
            className="absolute right-2 top-1/2 flex size-6 -translate-y-1/2 items-center justify-center rounded-full text-muted-foreground hover:bg-accent hover:text-foreground"
           >
            <X className="size-3.5" />
           </button>
          ) : null}
         </div>
         {activeCategory ? (
          <button
           type="button"
           onClick={() => setActiveCategory(null)}
           className="inline-flex items-center gap-1 rounded-full border border-foreground/30 bg-accent/50 px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent/70"
          >
           {activeCategory}
           <X className="size-3" />
          </button>
         ) : null}
        </div>

        <div className="flex flex-wrap gap-2">
         {severityFilterOptions.map((option) => {
          const isActive = severityFilter === option.id;
          return (
           <button
            key={option.id}
            type="button"
            onClick={() => setSeverityFilter(option.id)}
            className={cn(
             "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors",
             isActive
              ? "border-foreground/30 bg-foreground text-background"
              : "border-border bg-[rgba(28,28,28,0.03)] text-muted-foreground hover:border-foreground/20 hover:text-foreground",
            )}
           >
            {option.icon}
            {option.label}
           </button>
          );
         })}
        </div>
       </CardHeader>
       <CardContent className="space-y-3 p-6 pt-0 md:p-8 md:pt-0">
        {filteredGroupedIssues.length > 0 ? (
         filteredGroupedIssues.map((issue) => <IssueItem key={issue.id} issue={issue} />)
        ) : groupedIssues.length === 0 ? (
         <div className="rounded-2xl border border-dashed border-emerald-500/30 bg-emerald-500/5 px-6 py-14 text-center">
          <CheckCircle2 className="mx-auto size-12 text-emerald-500" />
          <p className="mt-4 text-base font-semibold text-emerald-600 dark:text-emerald-300">
           Документ прошёл проверку без ошибок!
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
           Замечаний не найдено, документ готов к сдаче.
          </p>
         </div>
        ) : (
         <div className="rounded-2xl border border-dashed border-border bg-[rgba(28,28,28,0.03)] px-6 py-14 text-center">
          <ShieldCheck className="mx-auto size-10 text-muted-foreground" />
          <p className="mt-3 text-base font-semibold text-foreground">
           По фильтру ничего не найдено
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
           Попробуйте изменить фильтры или поисковый запрос.
          </p>
          <Button
           variant="outline"
           size="sm"
           className="mt-4 rounded-xl"
           onClick={() => {
            setSearchQuery("");
            setSeverityFilter("all");
            setActiveCategory(null);
           }}
          >
           Сбросить фильтры
          </Button>
         </div>
        )}
       </CardContent>
      </Card>
     </motion.div>

     <motion.div initial="hidden" animate="show" variants={fadeUp}>
      <div className="space-y-4">
       <CategoryBreakdown
        categoriesMap={categoriesMap}
        activeCategory={activeCategory}
        onToggle={setActiveCategory}
       />
       <ValidatorSummary validators={currentReport?.validators} />
      </div>
     </motion.div>
    </div>


    <Separator className="bg-border/70" />

    <div className="pb-4 text-center text-sm text-muted-foreground">
     Отчёт создан для: {fileName} | Профиль: {resolvedProfileName}
    </div>
   </div>
  </div>
 );
};

export default ReportPage;
