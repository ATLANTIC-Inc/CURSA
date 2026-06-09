import { AnimatePresence, motion } from "framer-motion";
import { ArrowUpRight, FileText, UploadCloud } from "lucide-react";
import { FC, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { DropzoneOptions, useDropzone } from "react-dropzone";
import toast, { Toaster } from "react-hot-toast";
import { useNavigate } from "react-router-dom";
import { CheckHistoryContext } from "../App";
import { documentsApi } from "../api/client";
import AppPageLayout from "../components/layout/AppPageLayout";
import { Button } from "../components/ui/button";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "../components/ui/select";
import { cn } from "../lib/utils";
import type { ValidationReport } from "../types";

interface UploadPageProps {
 className?: string;
}

interface Profile {
 id: string;
 name: string;
 university: string;
 description?: string;
 is_system?: boolean;
}

interface HistoryItem {
 fileName: string;
 timestamp: number;
 totalIssues: number;
 score: number;
 reportData: ValidationReport;
 profileId: string;
}

interface CheckHistoryContextType {
 addToHistory: (item: HistoryItem) => void;
}

const PROFILE_STORAGE_KEY = "cursa_profile";
const PROFILE_USER_SELECTED_KEY = "cursa_profile_user_selected";

const UploadPage: FC<UploadPageProps> = ({ className = "" }) => {
 const navigate = useNavigate();
 const { addToHistory } = useContext(CheckHistoryContext) as CheckHistoryContextType;

 const toastStyle = useMemo(
  () => ({
   background: "oklch(var(--card))",
   color: "oklch(var(--card-foreground))",
   border: "1px solid oklch(var(--border))",
   borderRadius: "16px",
   boxShadow: "0 20px 60px color-mix(in srgb, black 22%, transparent)",
  }),
  [],
 );

 const [file, setFile] = useState<File | null>(null);
 const [isProcessing, setIsProcessing] = useState<boolean>(false);
 const [uploadProgress, setUploadProgress] = useState<number>(0);
 const [profiles, setProfiles] = useState<Profile[]>([]);
 const [selectedProfile, setSelectedProfile] = useState<string>("bgpu_2023");

 const selectedProfileData = useMemo(() => {
  return profiles.find((profile) => profile.id === selectedProfile) ?? null;
 }, [profiles, selectedProfile]);

 useEffect((): void => {
  const loadProfiles = async (): Promise<void> => {
   try {
    const accessToken = localStorage.getItem("access_token") || undefined;
    const loadedProfiles = await documentsApi.getProfiles(accessToken);

    if (Array.isArray(loadedProfiles) && loadedProfiles.length > 0) {
     setProfiles(loadedProfiles as Profile[]);
     const savedProfile = localStorage.getItem(PROFILE_STORAGE_KEY);
     const hasUserSelectedProfile =
      localStorage.getItem(PROFILE_USER_SELECTED_KEY) === "1";
     const defaultProfileId =
      (loadedProfiles.find((profile) => (profile as Profile).id === "bgpu_2023") as
       | Profile
       | undefined)?.id ?? (loadedProfiles[0] as Profile).id;
     if (
      hasUserSelectedProfile &&
      savedProfile &&
      loadedProfiles.find((profile) => (profile as Profile).id === savedProfile)
     ) {
      setSelectedProfile(savedProfile);
     } else {
      setSelectedProfile(defaultProfileId);
      localStorage.setItem(PROFILE_STORAGE_KEY, defaultProfileId);
     }
    }
   } catch (error) {
    const message = error instanceof Error ? error.message : "Не удалось загрузить профили";
    console.error("Failed to load profiles:", message);
   }
  };

  loadProfiles();
 }, []);

 const onDrop = useCallback(
  (acceptedFiles: File[]): void => {
   if (!acceptedFiles.length) return;

   const selectedFile = acceptedFiles[0];
   if (!selectedFile.name.toLowerCase().endsWith(".docx")) {
    toast.error("Поддерживается только формат .docx", { style: toastStyle });
    return;
   }

   if (selectedFile.size > 20 * 1024 * 1024) {
    toast.error("Файл слишком велик (макс 20 МБ)", { style: toastStyle });
    return;
   }

   setFile(selectedFile);
   toast.success("Файл готов к обработке", { style: toastStyle });
  },
  [toastStyle],
 );

 const dropzoneOptions: DropzoneOptions = {
  onDrop,
  accept: {
   "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  },
  maxFiles: 1,
 };

 const { getRootProps, getInputProps, isDragActive } = useDropzone(dropzoneOptions);

 const handleProfileChange = useCallback((profileId: string): void => {
  setSelectedProfile(profileId);
  localStorage.setItem(PROFILE_STORAGE_KEY, profileId);
  localStorage.setItem(PROFILE_USER_SELECTED_KEY, "1");
 }, []);

 const handleProcess = async (): Promise<void> => {
  if (!file) return;

  setIsProcessing(true);
  setUploadProgress(12);

  try {
  localStorage.setItem(PROFILE_STORAGE_KEY, selectedProfile || "bgpu_2023");
   setUploadProgress(34);

   const reportData = await documentsApi.validate(
    file,
    selectedProfile || "bgpu_2023",
    localStorage.getItem("access_token") || undefined,
   );

   setUploadProgress(100);

   const totalIssues = Array.isArray((reportData as { issues?: unknown[] })?.issues)
    ? ((reportData as { issues?: unknown[] }).issues?.length ?? 0)
    : ((reportData as { check_results?: { total_issues_count?: number } })?.check_results
      ?.total_issues_count ?? 0);

   const resolvedScore =
    (reportData?.score as number | undefined) ??
    ((reportData as { check_results?: { score?: number } })?.check_results?.score ?? 0);

   addToHistory({
    fileName: file.name,
    timestamp: Date.now(),
    totalIssues,
    score: resolvedScore,
    reportData: reportData as unknown as ValidationReport,
    profileId: selectedProfile || "bgpu_2023",
   });

   navigate("/report", {
    state: {
     reportData,
     fileName: file.name,
      profileId: selectedProfile || "bgpu_2023",
     profileName: selectedProfileData?.university || selectedProfileData?.name || "ГОСТ",
    },
   });
  } catch (error) {
   const message = error instanceof Error ? error.message : "Не удалось обработать документ";
   toast.error(message, { style: toastStyle });
   setIsProcessing(false);
   setUploadProgress(0);
  }
 };

 const handleClearFile = (): void => {
  if (!isProcessing) {
   setFile(null);
   setUploadProgress(0);
  }
 };

 return (
  <AppPageLayout title="Главная" className={className}>
   <Toaster position="bottom-center" />

   <div className="flex h-[calc(100vh-6rem)] w-full items-center justify-center p-4 md:p-8">
    <AnimatePresence mode="wait">
     {!file ? (
      <motion.div
       key="dropzone"
       initial={{ opacity: 0, y: 18 }}
       animate={{ opacity: 1, y: 0 }}
       exit={{ opacity: 0, scale: 0.98 }}
       transition={{ duration: 0.28 }}
       className="w-full flex flex-col items-center justify-center gap-6"
      >
       <div
        {...getRootProps()}
        className={cn(
         "flex w-full max-w-[33vw] aspect-video cursor-pointer flex-col items-center justify-center rounded-2xl border-[3px] border-dashed transition-all duration-200",
         isDragActive
          ? "border-primary bg-primary/5"
          : "border-border bg-[rgba(28,28,28,0.03)] hover:border-foreground/20 hover:bg-accent/30",
        )}
       >
        <input {...getInputProps()} />

        <div className="mx-auto mb-6 flex size-20 items-center justify-center rounded-3xl bg-accent/50 text-muted-foreground">
         <UploadCloud className="size-10" />
        </div>

        <div className="space-y-3 text-center">
         <h1 className="font-sans text-2xl font-semibold tracking-[-0.04em] text-foreground md:text-3xl">
          {isDragActive ? "Отпустите документ" : "Перетащите .docx сюда"}
         </h1>
         <p className="mx-auto max-w-sm text-sm text-muted-foreground md:text-base">
          Или нажмите, чтобы выбрать файл.
         </p>
        </div>
       </div>

       <div className="w-full max-w-[33vw] flex flex-col gap-2">
        <label className="text-sm font-medium text-foreground tracking-tight">Профиль проверки</label>
        <Select value={selectedProfile} onValueChange={handleProfileChange}>
         <SelectTrigger className="w-full bg-card h-12 rounded-xl border-border">
          <SelectValue placeholder="Выберите профиль ГОСТ" />
         </SelectTrigger>
         <SelectContent className="rounded-xl">
          {profiles.map((profile) => (
           <SelectItem key={profile.id} value={profile.id} className="rounded-lg">
            {profile.name} {profile.university ? `(${profile.university})` : ""}
           </SelectItem>
          ))}
         </SelectContent>
        </Select>
       </div>
      </motion.div>
     ) : (
      <motion.div
       key="file-ready"
       initial={{ opacity: 0, scale: 0.97 }}
       animate={{ opacity: 1, scale: 1 }}
       exit={{ opacity: 0, scale: 0.97 }}
       transition={{ duration: 0.28 }}
       className="w-full flex items-center justify-center"
      >
       <div className="flex w-full max-w-[33vw] aspect-video flex-col items-center justify-center rounded-2xl border-[3px] border-dashed border-border bg-[rgba(28,28,28,0.03)] p-6 md:p-12 transition-all duration-200">
        <div className="w-full max-w-md space-y-8">
         <div className="flex items-start justify-between gap-4">
          <div className="space-y-1.5">
           <p className="text-xs font-semibold uppercase tracking-[0.24em] text-muted-foreground">
            Документ готов
           </p>
           <h2 className="font-sans text-2xl font-semibold tracking-[-0.04em] text-foreground md:text-3xl">
            Начать проверку?
           </h2>
          </div>
          <button
           type="button"
           onClick={handleClearFile}
           disabled={isProcessing}
           aria-label="Очистить выбранный файл"
           title="Очистить выбранный файл"
           className="inline-flex size-11 items-center justify-center rounded-2xl border border-border bg-background text-muted-foreground transition-colors hover:bg-accent hover:text-foreground disabled:opacity-50"
          >
           <ArrowUpRight className="size-5 rotate-45" />
          </button>
         </div>

         <div className="rounded-2xl border border-border bg-card p-5 shadow-none">
          <div className="flex items-center gap-4">
           <div className="flex size-14 shrink-0 items-center justify-center rounded-[18px] bg-accent text-foreground">
            <FileText className="size-6" />
           </div>
           <div className="min-w-0 flex-1">
            <div className="truncate font-medium text-foreground text-base">
             {file.name}
            </div>
            <div className="mt-1 flex items-center gap-2 text-sm text-muted-foreground">
             <span>{(file.size / 1024 / 1024).toFixed(2)} МБ</span>
             <span>·</span>
             <span>DOCX</span>
            </div>
           </div>
          </div>
         </div>

         <div className="space-y-4">
          <div className="flex flex-col gap-2">
           <label className="text-sm font-medium text-foreground tracking-tight">Профиль проверки</label>
           <Select
            value={selectedProfile}
            onValueChange={handleProfileChange}
            disabled={isProcessing}
           >
            <SelectTrigger className="w-full bg-card h-12 rounded-xl border-border">
             <SelectValue placeholder="Выберите профиль ГОСТ" />
            </SelectTrigger>
            <SelectContent className="rounded-xl">
             {profiles.map((profile) => (
              <SelectItem key={profile.id} value={profile.id} className="rounded-lg">
               {profile.name} {profile.university ? `(${profile.university})` : ""}
              </SelectItem>
             ))}
            </SelectContent>
           </Select>
          </div>

          {isProcessing ? (
           <div className="overflow-hidden rounded-full bg-muted">
            <motion.div
             initial={{ width: 0 }}
             animate={{ width: `${uploadProgress}%` }}
             transition={{ duration: 0.3, ease: "easeOut" }}
             className="h-2 rounded-full bg-primary"
            />
           </div>
          ) : null}

          <Button
           className="h-14 w-full rounded-2xl text-base font-semibold transition-all hover:scale-[1.02]"
           onClick={handleProcess}
           disabled={isProcessing}
          >
           {isProcessing ? `Анализируем файл... ${uploadProgress}%` : "Запустить анализ"}
          </Button>
         </div>
        </div>
       </div>
      </motion.div>
     )}
    </AnimatePresence>
   </div>
  </AppPageLayout>
 );
};

export default UploadPage;

