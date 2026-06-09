import {
    AlertCircle,
    ArrowRight,
    CheckCircle2,
    FileText,
    Loader2,
    Trash2,
    Upload,
    UploadCloud,
} from "lucide-react";
import { FC, useCallback, useContext, useRef, useState } from "react";
import { useDropzone } from "react-dropzone";
import { useNavigate } from "react-router-dom";

import { CheckHistoryContext } from "../App";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/card";
import { documentsApi, getApiErrorMessage } from "../api/client";
import { cn } from "../lib/utils";

interface CheckPageProps {
    className?: string;
}

const STEPS = ["Выбор файла", "Проверка документа", "Анализ результатов"] as const;

function formatFileSize(bytes: number): string {
    if (bytes === 0) return "0 Байт";
    const k = 1024;
    const sizes = ["Байт", "КБ", "МБ", "ГБ"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
}

const CheckPage: FC<CheckPageProps> = ({ className = "" }) => {
    const navigate = useNavigate();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const { history: checkHistory, addToHistory } = useContext(CheckHistoryContext) as any;

    const [file, setFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [activeStep, setActiveStep] = useState(0);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const onDrop = useCallback((acceptedFiles: File[]) => {
        if (acceptedFiles.length > 0) {
            const selected = acceptedFiles[0];
            setFile(selected);
            setError("");
            setActiveStep(1);
        }
    }, []);

    const onDropRejected = useCallback((fileRejections: any[]) => {
        const rejection = fileRejections[0];
        if (rejection) {
            if (rejection.errors.some((e: any) => e.code === "file-invalid-type")) {
                setError("Пожалуйста, загрузите файл в формате DOCX (Word Document)");
            } else if (rejection.errors.some((e: any) => e.code === "file-too-large")) {
                setError("Файл слишком большой. Максимальный размер — 10 МБ");
            } else {
                setError("Невозможно загрузить файл. Проверьте формат и размер файла.");
            }
        }
    }, []);

    const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
        accept: {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
        },
        maxFiles: 1,
        maxSize: 10485760,
        onDrop,
        onDropRejected,
    });

    const handleUpload = async () => {
        if (!file) {
            setError("Пожалуйста, выберите файл");
            return;
        }

        setLoading(true);
        setError("");
        setActiveStep(2);

        try {
            const reportData = await documentsApi.validate(
                file,
                "bgpu_2023",
                localStorage.getItem("access_token") || undefined,
            );
            const totalIssues =
                reportData?.check_results?.total_issues_count ??
                reportData?.total_issues_count ??
                0;

            addToHistory({
                fileName: file.name,
                timestamp: Date.now(),
                totalIssues,
                score: reportData?.check_results?.score ?? 0,
                reportData,
            });

            navigate("/report", {
                state: { reportData, fileName: file.name },
            });
        } catch (err) {
            console.error("Ошибка при загрузке файла:", getApiErrorMessage(err));
            setError(
                getApiErrorMessage(
                    err,
                    "Произошла ошибка при загрузке файла. Пожалуйста, попробуйте ещё раз.",
                ),
            );
            setActiveStep(1);
        } finally {
            setLoading(false);
        }
    };

    const handleReset = () => {
        setFile(null);
        setError("");
        setActiveStep(0);
        if (fileInputRef.current) fileInputRef.current.value = "";
    };

    return (
        <div className={cn("@container/main flex flex-1 flex-col gap-6 px-4 py-4 md:px-6 md:py-6", className)}>
            {/* Header */}
            <div className="text-center">
                <h1 className="text-3xl font-bold tracking-tight text-foreground">
                    Проверка курсовой работы
                </h1>
                <p className="mx-auto mt-2 max-w-xl text-sm text-muted-foreground">
                    Загрузите документ в формате DOCX для проверки на соответствие требованиям
                    оформления. Система проанализирует структуру, форматирование и стиль документа.
                </p>
            </div>

            {/* Step indicator */}
            <div className="mx-auto flex w-full max-w-lg items-center gap-0">
                {STEPS.map((label, index) => {
                    const done = index < activeStep;
                    const active = index === activeStep;
                    const isLast = index === STEPS.length - 1;
                    return (
                        <div key={label} className="flex flex-1 items-center">
                            <div className="flex flex-col items-center gap-1.5 min-w-0">
                                <div
                                    className={cn(
                                        "flex size-8 items-center justify-center rounded-full border-2 text-sm font-semibold transition-colors",
                                        done
                                            ? "border-primary bg-primary text-primary-foreground"
                                            : active
                                            ? "border-primary bg-primary/10 text-primary"
                                            : "border-border bg-card text-muted-foreground",
                                    )}
                                >
                                    {done ? <CheckCircle2 className="size-4" /> : index + 1}
                                </div>
                                <span
                                    className={cn(
                                        "text-center text-[11px] leading-tight transition-colors",
                                        active ? "font-semibold text-foreground" : "text-muted-foreground",
                                    )}
                                >
                                    {label}
                                </span>
                            </div>
                            {!isLast && (
                                <div
                                    className={cn(
                                        "mb-5 h-px flex-1 mx-2 transition-colors",
                                        done ? "bg-primary" : "bg-border",
                                    )}
                                />
                            )}
                        </div>
                    );
                })}
            </div>

            {/* Step content */}
            <div className="mx-auto w-full max-w-2xl space-y-4">

                {/* Step 0: Drop zone */}
                {activeStep === 0 && (
                    <>
                        <div
                            {...getRootProps()}
                            className={cn(
                                "flex min-h-[260px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 text-center transition-colors",
                                isDragReject
                                    ? "border-destructive bg-destructive/5 text-destructive"
                                    : isDragActive
                                    ? "border-primary bg-primary/5 text-primary"
                                    : "border-border bg-card text-muted-foreground hover:border-primary/50 hover:bg-muted/30",
                            )}
                        >
                            <input {...getInputProps()} ref={fileInputRef} />
                            <UploadCloud
                                className={cn(
                                    "mb-4 size-14 transition-colors",
                                    isDragReject
                                        ? "text-destructive"
                                        : isDragActive
                                        ? "text-primary"
                                        : "text-muted-foreground",
                                )}
                            />
                            {isDragReject ? (
                                <p className="text-base font-semibold">Только файлы формата DOCX</p>
                            ) : isDragActive ? (
                                <p className="text-base font-semibold">Отпустите файл здесь…</p>
                            ) : (
                                <>
                                    <p className="mb-1 text-base font-semibold text-foreground">
                                        Перетащите файл сюда или нажмите для выбора
                                    </p>
                                    <p className="mb-4 text-sm text-muted-foreground">
                                        Поддерживается формат DOCX (Microsoft Word)
                                    </p>
                                    <Button
                                        type="button"
                                        variant="default"
                                        size="default"
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            fileInputRef.current?.click();
                                        }}
                                        className="gap-2"
                                    >
                                        <Upload className="size-4" />
                                        Выбрать файл
                                    </Button>
                                    <p className="mt-4 text-xs text-muted-foreground">
                                        Максимальный размер файла: 10 МБ
                                    </p>
                                </>
                            )}
                        </div>

                        {/* Error */}
                        {error && (
                            <div className="flex items-start gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
                                <AlertCircle className="mt-0.5 size-4 shrink-0" />
                                <span>{error}</span>
                            </div>
                        )}

                        {/* Recent history */}
                        <div className="space-y-3 pt-2">
                            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">
                                Недавние проверки
                            </p>
                            {checkHistory.length > 0 ? (
                                <>
                                    {checkHistory.slice(0, 3).map((item, index) => (
                                        <button
                                            key={index}
                                            type="button"
                                            onClick={() =>
                                                navigate("/report", {
                                                    state: {
                                                        reportData: item.reportData,
                                                        fileName: item.fileName,
                                                    },
                                                })
                                            }
                                            className="flex w-full items-center justify-between gap-4 rounded-2xl border border-border bg-card px-4 py-3 text-left transition-colors hover:bg-muted/30"
                                        >
                                            <div className="flex min-w-0 items-center gap-3">
                                                <FileText className="size-4 shrink-0 text-muted-foreground" />
                                                <div className="min-w-0">
                                                    <p className="truncate text-sm font-semibold text-foreground">
                                                        {item.fileName || "Документ без имени"}
                                                    </p>
                                                    <p className="text-xs text-muted-foreground">
                                                        {new Date(item.timestamp).toLocaleDateString("ru-RU")}
                                                    </p>
                                                </div>
                                            </div>
                                            <ArrowRight className="size-4 shrink-0 text-muted-foreground" />
                                        </button>
                                    ))}
                                    {checkHistory.length > 3 && (
                                        <button
                                            type="button"
                                            onClick={() => navigate("/history")}
                                            className="flex items-center gap-1 text-sm text-muted-foreground transition-colors hover:text-foreground"
                                        >
                                            Смотреть всю историю
                                            <ArrowRight className="size-3.5" />
                                        </button>
                                    )}
                                </>
                            ) : (
                                <div className="rounded-2xl border border-dashed border-border bg-card px-5 py-8 text-center text-sm text-muted-foreground">
                                    Нет недавних проверок
                                </div>
                            )}
                        </div>
                    </>
                )}

                {/* Step 1: File ready */}
                {activeStep === 1 && (
                    <>
                        <Card className="shadow-none">
                            <CardHeader className="pb-4">
                                <CardTitle className="text-xl font-semibold">
                                    Файл готов к проверке
                                </CardTitle>
                                <p className="text-sm text-muted-foreground">
                                    Нажмите «Проверить» для анализа документа
                                </p>
                            </CardHeader>
                            <CardContent className="space-y-4">
                                {/* File info row */}
                                <div className="flex items-center gap-4 rounded-2xl border border-border bg-muted/20 px-4 py-4">
                                    <div className="flex size-10 shrink-0 items-center justify-center rounded-xl border border-border bg-card">
                                        <FileText className="size-5 text-primary" />
                                    </div>
                                    <div className="min-w-0 flex-1">
                                        <p className="truncate text-sm font-semibold text-foreground">
                                            {file?.name ?? "document.docx"}
                                        </p>
                                        <p className="text-xs text-muted-foreground">
                                            {file ? formatFileSize(file.size) : ""} · DOCX документ
                                        </p>
                                    </div>
                                    <button
                                        type="button"
                                        onClick={handleReset}
                                        title="Удалить файл"
                                        className="flex size-8 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
                                    >
                                        <Trash2 className="size-4" />
                                    </button>
                                </div>

                                {/* Buttons */}
                                <div className="flex justify-end gap-3">
                                    <Button variant="outline" onClick={handleReset}>
                                        Отмена
                                    </Button>
                                    <Button
                                        variant="default"
                                        onClick={handleUpload}
                                        disabled={loading}
                                        className="gap-2"
                                    >
                                        <CheckCircle2 className="size-4" />
                                        Проверить
                                    </Button>
                                </div>
                            </CardContent>
                        </Card>

                        {/* Error */}
                        {error && (
                            <div className="flex items-start gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
                                <AlertCircle className="mt-0.5 size-4 shrink-0" />
                                <span>{error}</span>
                            </div>
                        )}
                    </>
                )}

                {/* Step 2: Analyzing */}
                {activeStep === 2 && (
                    <Card className="shadow-none">
                        <CardContent className="flex flex-col items-center justify-center py-16">
                            <Loader2 className="mb-6 size-14 animate-spin text-primary" />
                            <h2 className="mb-2 text-xl font-semibold text-foreground">
                                Анализ документа
                            </h2>
                            <p className="max-w-sm text-center text-sm text-muted-foreground">
                                Пожалуйста, подождите. Система проверяет форматирование, структуру и
                                стиль вашего документа. Это может занять до 30 секунд.
                            </p>
                        </CardContent>
                    </Card>
                )}
            </div>
        </div>
    );
};

export default CheckPage;
