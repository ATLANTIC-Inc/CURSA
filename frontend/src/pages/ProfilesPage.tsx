import { AnimatePresence, motion } from "framer-motion";
import {
    AlertCircle,
    ArrowRightLeft,
    BarChart3,
    BookMarked,
    ChevronDown,
    ChevronUp,
    Copy,
    FileDown,
    FileText,
    FolderKanban,
    GraduationCap,
    LayoutList,
    ListTree,
    Loader2,
    MoreVertical,
    Pencil,
    Pin,
    Plus,
    Ruler,
    School,
    ShieldCheck,
    Table2,
    Trash2,
    Type,
} from "lucide-react";
import { FC, ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";

import { getApiErrorMessage, profilesApi } from "../api/client";
import ProfileBulkOperations from "../components/ProfileBulkOperations";
import ProfileComparison from "../components/ProfileComparison";
import ProfileEditor from "../components/ProfileEditor";
import ProfileHistory from "../components/ProfileHistory";
import ProfileImportExport from "../components/ProfileImportExport";
import ProfileStatistics from "../components/ProfileStatistics";
import ProfileValidation from "../components/ProfileValidation";
import AppPageLayout from "../components/layout/AppPageLayout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from "../components/ui/dialog";
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuLabel,
    DropdownMenuSeparator,
    DropdownMenuTrigger,
} from "../components/ui/dropdown-menu";
import { SearchField } from "../components/ui/search-field";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../components/ui/select";
import { Separator } from "../components/ui/separator";
import { Tabs, TabsList, TabsTrigger } from "../components/ui/tabs";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "../components/ui/tooltip";
import { cn } from "../lib/utils";

interface FontSettings {
 name: string;
 size: number;
 color: string;
}

interface Margins {
 left: number;
 right: number;
 top: number;
 bottom: number;
}

interface HeadingSettings {
 font_size: number;
 alignment: string;
 space_after?: number;
 first_line_indent?: number;
}

interface BibliographySettings {
 style: string;
 font_size?: number;
 sort_order: string;
 min_sources?: number;
 max_age_years?: number;
}

interface ProfileRules {
 font: FontSettings;
 margins: Margins;
 line_spacing: number;
 first_line_indent: number;
 paragraph_alignment: string;
 headings: {
  h1: HeadingSettings;
  h2: HeadingSettings;
 };
 tables: {
  font_size: number;
  line_spacing: number;
 };
 captions: {
  font_size: number;
  separator: string;
  alignment: string;
 };
 lists: {
  font_size: number;
  left_indent: number;
 };
 footnotes: {
  font_size: number;
  line_spacing: number;
 };
 bibliography?: BibliographySettings;
 required_sections: string[];
}

interface Profile {
 id: string;
 name: string;
 description?: string;
 category: "gost" | "university" | "custom";
 university?: string | { full_name?: string; short_name?: string };
 version?: string;
 is_system?: boolean;
 created_at?: string;
 updated_at?: string;
}

interface ProfileData extends Profile {
 extends?: string;
 rules: ProfileRules;
}

interface ProfileFormData {
 name: string;
 description?: string;
 category: "gost" | "university" | "custom";
 university?: string;
 version?: string;
 rules?: ProfileRules;
}

interface ProfilesNavigationState {
 mode?: "manage" | "edit" | "import-export" | "compare" | "statistics" | "bulk" | "create";
 profileId?: string;
 source?: string;
}

interface ProfilesEntryContext {
 source?: string;
 message: string;
}

interface ImportResult {
 id: string;
 name: string;
}

interface CategoryCounts {
 all: number;
 gost: number;
 university: number;
 custom: number;
}

interface RuleCardProps {
 title: string;
 icon: ReactNode;
 children: ReactNode;
 delay: number;
 collapsible?: boolean;
 isOpen?: boolean;
 onToggle?: () => void;
}

interface RuleItemProps {
 label: string;
 value: string | number;
}

interface ProfilesPageProps {}

type DetailTab = "overview" | "rules" | "diagnostics";
type ProfileSortMode = "name_asc" | "name_desc" | "updated_desc" | "category";
type UniversityValue = Profile["university"];

const pagePanelClass = "border-border bg-card text-card-foreground shadow-none -sm";

const formatUniversity = (value: UniversityValue): string => {
 if (typeof value === "string") {
  return value;
 }

 if (value && typeof value === "object") {
  return value.short_name || value.full_name || "";
 }

 return "";
};

const normalizeProfile = <T extends Profile>(profile: T): T => ({
 ...profile,
 university: formatUniversity(profile.university),
});

const getCategoryLabel = (category: Profile["category"]): string => {
 switch (category) {
  case "gost":
   return "ГОСТ";
  case "university":
   return "Университет";
  default:
   return "Пользовательский";
 }
};

const getAlignmentLabel = (value: string): string => {
 switch (value) {
  case "JUSTIFY":
   return "По ширине";
  case "CENTER":
   return "По центру";
  case "LEFT":
   return "По левому краю";
  case "RIGHT":
   return "По правому краю";
  default:
   return value;
 }
};

const getCategoryIcon = (category: Profile["category"], className?: string) => {
 switch (category) {
  case "gost":
   return <ShieldCheck className={className} />;
  case "university":
   return <GraduationCap className={className} />;
  default:
   return <FileText className={className} />;
 }
};

const RuleCard: FC<RuleCardProps> = ({
 title,
 icon,
 children,
 delay,
 collapsible = false,
 isOpen = true,
 onToggle,
}) => (
 <motion.div
  initial={{ opacity: 0, y: 10 }}
  animate={{ opacity: 1, y: 0 }}
  transition={{ duration: 0.2, delay }}
  className="h-full"
 >
  <Card className={cn(pagePanelClass, "h-full rounded-2xl")}>
  <CardHeader className="space-y-0 pb-3">
   <div className="flex items-center justify-between gap-3">
    <div className="flex items-center gap-3">
    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent/70 text-muted-foreground">
     {icon}
    </div>
    <CardTitle className="text-sm font-semibold tracking-[-0.01em] md:text-base">{title}</CardTitle>
    </div>
    {collapsible ? (
    <Button variant="ghost" size="icon" className="h-8 w-8" onClick={onToggle}>
     {isOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
    </Button>
    ) : null}
   </div>
  </CardHeader>
  {(!collapsible || isOpen) ? (
   <CardContent className="flex h-full flex-col gap-3">{children}</CardContent>
  ) : null}
  </Card>
 </motion.div>
);

const RuleItem: FC<RuleItemProps> = ({ label, value }) => (
 <div className="flex items-center justify-between gap-4 text-sm">
  <span className="text-muted-foreground">{label}</span>
  <span className="text-right font-medium text-foreground">{value}</span>
 </div>
);

const ProfilesPage: FC<ProfilesPageProps> = () => {
 const location = useLocation();
 const navigationState = (location.state as ProfilesNavigationState | null) ?? null;
 const navigationAppliedRef = useRef<boolean>(false);

 const [profiles, setProfiles] = useState<Profile[]>([]);
 const [selectedId, setSelectedId] = useState<string | null>(null);
 const [profileData, setProfileData] = useState<ProfileData | null>(null);
 const [editorSeed, setEditorSeed] = useState<ProfileFormData | null>(null);
 const [pendingNavigationMode, setPendingNavigationMode] =
  useState<ProfilesNavigationState | null>(null);
 const [entryContext, setEntryContext] = useState<ProfilesEntryContext | null>(null);

 const [loading, setLoading] = useState<boolean>(true);
 const [loadingDetails, setLoadingDetails] = useState<boolean>(false);
 const [error, setError] = useState<string | null>(null);

 const [categoryTab, setCategoryTab] = useState<"all" | "gost" | "university">("all");
 const [searchQuery, setSearchQuery] = useState<string>("");
 const [isEditing, setIsEditing] = useState<boolean>(false);
 const [isCreating, setIsCreating] = useState<boolean>(false);
 const [deleteDialogOpen, setDeleteDialogOpen] = useState<boolean>(false);
 const [showComparison, setShowComparison] = useState<boolean>(false);
 const [showImportExport, setShowImportExport] = useState<boolean>(false);
 const [showStatistics, setShowStatistics] = useState<boolean>(false);
 const [showBulkOperations, setShowBulkOperations] = useState<boolean>(false);
 const [detailTab, setDetailTab] = useState<DetailTab>("overview");
 const [sortMode, setSortMode] = useState<ProfileSortMode>("updated_desc");
 const [pinnedProfileIds, setPinnedProfileIds] = useState<string[]>([]);
 const [showOnlyPinned, setShowOnlyPinned] = useState<boolean>(false);
 const [compactCatalog, setCompactCatalog] = useState<boolean>(false);
 const [openRuleCards, setOpenRuleCards] = useState<Record<string, boolean>>({
  font: true,
  margins: true,
  headings: false,
  tables: false,
  lists: false,
  bibliography: false,
  structure: false,
 });

 useEffect(() => {
  try {
   const stored = localStorage.getItem("cursa_profiles_pinned");
   if (!stored) return;
   const parsed = JSON.parse(stored);
   if (Array.isArray(parsed)) {
    setPinnedProfileIds(parsed.filter((id): id is string => typeof id === "string"));
   }
  } catch (error) {
   console.error("Failed to restore pinned profiles", error);
  }
 }, []);

 useEffect(() => {
  localStorage.setItem("cursa_profiles_pinned", JSON.stringify(pinnedProfileIds));
 }, [pinnedProfileIds]);

 useEffect(() => {
  try {
   const stored = localStorage.getItem("cursa_profiles_compact_catalog");
   if (!stored) return;
   setCompactCatalog(stored === "true");
  } catch (error) {
   console.error("Failed to restore compact catalog mode", error);
  }
 }, []);

 useEffect(() => {
  localStorage.setItem("cursa_profiles_compact_catalog", compactCatalog ? "true" : "false");
 }, [compactCatalog]);

 const buildEditableSeed = useCallback((profile: ProfileData): ProfileFormData => {
  const university = formatUniversity(profile.university);

  return {
   name: profile.is_system ? `${profile.name} (Системный)` : profile.name,
   description: profile.description || "",
   category: profile.is_system ? "custom" : profile.category,
   university,
   version: profile.version || "1.0",
   rules: JSON.parse(JSON.stringify(profile.rules)),
  };
 }, []);

 const fetchProfiles = useCallback(async (): Promise<void> => {
  try {
   const data = await profilesApi.list<Profile>();
    const normalizedProfiles = data.map((profile) => normalizeProfile(profile));
    setProfiles(normalizedProfiles);
    if (normalizedProfiles.length > 0 && !selectedId) {
     setSelectedId(normalizedProfiles[0].id);
   }
  } catch (err) {
   console.error(err);
   setError("Ошибка загрузки профилей. Проверьте соединение.");
  } finally {
   setLoading(false);
  }
 }, [selectedId]);

 useEffect(() => {
  void fetchProfiles();
 }, [fetchProfiles]);

 const fetchProfileDetails = useCallback(async (id: string): Promise<void> => {
  setLoadingDetails(true);
  setError(null);
  try {
   const data = await profilesApi.getById<ProfileData>(id);
     setProfileData(normalizeProfile(data));
  } catch (err) {
   console.error(err);
   setError("Ошибка загрузки профиля. Проверьте соединение.");
   setProfileData(null);
  } finally {
   setLoadingDetails(false);
  }
 }, []);

 useEffect(() => {
  if (selectedId && !isCreating) {
   void fetchProfileDetails(selectedId);
   setIsEditing(false);
  }
 }, [fetchProfileDetails, isCreating, selectedId]);

 const handleCreateStart = useCallback((seedData: ProfileFormData | null = null): void => {
  setIsCreating(true);
  setIsEditing(false);
  setEditorSeed(seedData);
  setShowComparison(false);
  setShowImportExport(false);
  setShowStatistics(false);
  setShowBulkOperations(false);
  setDetailTab("overview");
  setSelectedId(null);
  setProfileData(null);
 }, []);

 const handleEditStart = useCallback((): void => {
  setIsEditing(true);
  setIsCreating(false);
  setEditorSeed(null);
  setShowComparison(false);
  setShowImportExport(false);
  setShowStatistics(false);
  setShowBulkOperations(false);
  setDetailTab("rules");
 }, []);

 const handleCancel = useCallback((): void => {
  setIsCreating(false);
  setIsEditing(false);
  setEditorSeed(null);
  setShowComparison(false);
  setShowImportExport(false);
  setShowStatistics(false);
  setShowBulkOperations(false);
  setDetailTab("overview");
  if (!selectedId && profiles.length > 0) {
   setSelectedId(profiles[0].id);
  }
 }, [profiles, selectedId]);

 const handleShowComparison = useCallback((): void => {
  setShowComparison(true);
  setEditorSeed(null);
  setShowImportExport(false);
  setShowStatistics(false);
  setShowBulkOperations(false);
  setIsEditing(false);
  setIsCreating(false);
 }, []);

 const handleShowImportExport = useCallback((): void => {
  setShowImportExport(true);
  setEditorSeed(null);
  setShowComparison(false);
  setShowStatistics(false);
  setShowBulkOperations(false);
  setIsEditing(false);
  setIsCreating(false);
 }, []);

 const handleShowStatistics = useCallback((): void => {
  setShowStatistics(true);
  setEditorSeed(null);
  setShowImportExport(false);
  setShowComparison(false);
  setShowBulkOperations(false);
  setIsEditing(false);
  setIsCreating(false);
 }, []);

 const handleShowBulkOperations = useCallback((): void => {
  setShowBulkOperations(true);
  setEditorSeed(null);
  setShowStatistics(false);
  setShowImportExport(false);
  setShowComparison(false);
  setIsEditing(false);
  setIsCreating(false);
 }, []);

 useEffect(() => {
  if (navigationAppliedRef.current || !navigationState || profiles.length === 0) {
   return;
  }

  const requestedProfileId =
   navigationState.profileId &&
   profiles.some((profile) => profile.id === navigationState.profileId)
    ? navigationState.profileId
    : profiles[0]?.id;

  if (requestedProfileId) {
   setSelectedId(requestedProfileId);
  }

  if (navigationState.mode !== "edit") {
   setDetailTab("overview");
  }

  switch (navigationState.mode) {
   case "import-export":
    handleShowImportExport();
    setEntryContext({
     source: navigationState.source,
     message: "Импортируйте шаблон профиля через JSON.",
    });
    navigationAppliedRef.current = true;
    break;
   case "compare":
    handleShowComparison();
    navigationAppliedRef.current = true;
    break;
   case "statistics":
    handleShowStatistics();
    navigationAppliedRef.current = true;
    break;
   case "bulk":
    handleShowBulkOperations();
    navigationAppliedRef.current = true;
    break;
   case "create":
    handleCreateStart();
    setEntryContext({
     source: navigationState.source,
     message: "Создайте новый шаблон профиля, настройте параметры и сохраните.",
    });
    navigationAppliedRef.current = true;
    break;
   case "edit":
    setPendingNavigationMode({ ...navigationState, profileId: requestedProfileId });
    break;
   default:
    if (navigationState.source === "upload") {
     setEntryContext({
      source: navigationState.source,
      message: "Выберите шаблон, настройте параметры и загрузите файл.",
     });
    }
    navigationAppliedRef.current = true;
    break;
  }
 }, [
  handleCreateStart,
  handleShowBulkOperations,
  handleShowComparison,
  handleShowImportExport,
  handleShowStatistics,
  navigationState,
  profiles,
 ]);

 useEffect(() => {
  if (
   !pendingNavigationMode?.profileId ||
   !profileData ||
   profileData.id !== pendingNavigationMode.profileId
  ) {
   return;
  }

  if (pendingNavigationMode.mode === "edit") {
   if (profileData.is_system) {
    handleCreateStart(buildEditableSeed(profileData));
    setEntryContext({
     source: pendingNavigationMode.source,
     message:
      "Системный шаблон защищён, параметры можно изменить только при создании нового профиля.",
    });
   } else {
    handleEditStart();
    setEntryContext({
     source: pendingNavigationMode.source,
     message: "Редактируйте параметры выбранного профиля.",
    });
   }
  }

  navigationAppliedRef.current = true;
  setPendingNavigationMode(null);
 }, [buildEditableSeed, handleCreateStart, handleEditStart, pendingNavigationMode, profileData]);

 useEffect(() => {
  if (selectedId) {
   setDetailTab("overview");
  }
 }, [selectedId]);

 const handleImportSuccess = async (result: ImportResult): Promise<void> => {
  await fetchProfiles();
  if (result.id) {
   setSelectedId(result.id);
   setShowImportExport(false);
  }
 };

 const handleSave = async (data: ProfileFormData): Promise<void> => {
  try {
   if (isCreating) {
    const created = await profilesApi.create<ProfileData, ProfileFormData>(data);
    await fetchProfiles();
    setSelectedId(created.id);
    setIsCreating(false);
    toast.success("Профиль создан");
   } else if (selectedId) {
    await profilesApi.update<Record<string, unknown>, ProfileFormData>(selectedId, data);
    await fetchProfileDetails(selectedId);
    setIsEditing(false);
    await fetchProfiles();
    toast.success("Профиль сохранен");
   }
  } catch (err) {
   console.error("Error saving profile:", err);
    toast.error("Ошибка при сохранении профиля: " + getApiErrorMessage(err));
  }
 };

 const handleDuplicate = async (): Promise<void> => {
  if (!selectedId) return;
  try {
   const duplicated = await profilesApi.duplicate<ProfileData>(selectedId);
   await fetchProfiles();
   setSelectedId(duplicated.id);
    toast.success("Профиль дублирован");
  } catch (err) {
   console.error("Error duplicating profile:", err);
    toast.error("Ошибка при дублировании: " + getApiErrorMessage(err));
  }
 };

 const handleDuplicateById = async (id: string): Promise<void> => {
  try {
   const duplicated = await profilesApi.duplicate<ProfileData>(id);
   await fetchProfiles();
   setSelectedId(duplicated.id);
   toast.success("Профиль дублирован");
  } catch (err) {
   console.error("Error duplicating profile:", err);
   toast.error("Ошибка при дублировании: " + getApiErrorMessage(err));
  }
 };

 const handleDeleteConfirm = async (): Promise<void> => {
  try {
   if (!selectedId) return;
   await profilesApi.remove(selectedId);
   setDeleteDialogOpen(false);
   const data = await profilesApi.list<Profile>();
  const normalizedProfiles = data.map((profile) => normalizeProfile(profile));
  setProfiles(normalizedProfiles);
  if (normalizedProfiles.length > 0) {
   setSelectedId(normalizedProfiles[0].id);
   } else {
    setSelectedId(null);
    setProfileData(null);
   }
  toast.success("Профиль удален");
  } catch (err) {
   console.error("Error deleting profile:", err);
  toast.error("Ошибка при удалении: " + getApiErrorMessage(err));
   setDeleteDialogOpen(false);
  }
 };

 const togglePinProfile = useCallback((id: string): void => {
  setPinnedProfileIds((previous) =>
   previous.includes(id) ? previous.filter((item) => item !== id) : [id, ...previous],
  );
 }, []);

 const movePinnedProfile = useCallback((id: string, direction: "up" | "down"): void => {
  setPinnedProfileIds((previous) => {
   const index = previous.indexOf(id);
   if (index < 0) return previous;

   const targetIndex = direction === "up" ? index - 1 : index + 1;
   if (targetIndex < 0 || targetIndex >= previous.length) {
    return previous;
   }

   const next = [...previous];
   [next[index], next[targetIndex]] = [next[targetIndex], next[index]];
   return next;
  });
 }, []);

   const toggleActiveProfilePin = useCallback((): void => {
    if (!selectedId) {
     toast.error("Сначала выберите профиль");
     return;
    }

    setPinnedProfileIds((previous) => {
     const isPinned = previous.includes(selectedId);
     const next = isPinned
      ? previous.filter((item) => item !== selectedId)
      : [selectedId, ...previous];

     toast.success(isPinned ? "Профиль откреплен" : "Профиль закреплен");
     return next;
    });
   }, [selectedId]);

   const clearPinnedProfiles = useCallback((): void => {
    setPinnedProfileIds([]);
    setShowOnlyPinned(false);
    toast.success("Список закрепленных очищен");
   }, []);

 const toggleRuleCard = useCallback((key: string): void => {
  setOpenRuleCards((previous) => ({
   ...previous,
   [key]: !previous[key],
  }));
 }, []);

 const sortedAndFilteredProfiles = useMemo(() => {
  const query = searchQuery.toLowerCase();
  const filtered = profiles.filter((profile) => {
   const matchesCategory = categoryTab === "all" || profile.category === categoryTab;
   const matchesSearch =
    profile.name.toLowerCase().includes(query) ||
    (profile.description && profile.description.toLowerCase().includes(query));
   const matchesPinned = !showOnlyPinned || pinnedProfileIds.includes(profile.id);
   return matchesCategory && matchesSearch && matchesPinned;
  });

  return [...filtered].sort((left, right) => {
   if (sortMode === "name_asc") {
    return left.name.localeCompare(right.name, "ru", { sensitivity: "base" });
   }
   if (sortMode === "name_desc") {
    return right.name.localeCompare(left.name, "ru", { sensitivity: "base" });
   }
   if (sortMode === "category") {
    return left.category.localeCompare(right.category, "ru", { sensitivity: "base" });
   }

   const leftDate = new Date(left.updated_at || left.created_at || 0).getTime();
   const rightDate = new Date(right.updated_at || right.created_at || 0).getTime();
   return rightDate - leftDate;
  });
 }, [categoryTab, pinnedProfileIds, profiles, searchQuery, showOnlyPinned, sortMode]);

 const pinnedProfiles = useMemo(() => {
  const profileMap = new Map(sortedAndFilteredProfiles.map((profile) => [profile.id, profile]));
  return pinnedProfileIds
   .map((id) => profileMap.get(id))
   .filter((profile): profile is Profile => Boolean(profile));
 }, [pinnedProfileIds, sortedAndFilteredProfiles]);

 const recentProfiles = useMemo(() => {
  if (searchQuery || categoryTab !== "all" || showOnlyPinned) {
   return [] as Profile[];
  }

  return [...profiles]
   .filter((profile) => !pinnedProfileIds.includes(profile.id))
   .sort((left, right) => {
    const leftDate = new Date(left.updated_at || left.created_at || 0).getTime();
    const rightDate = new Date(right.updated_at || right.created_at || 0).getTime();
    return rightDate - leftDate;
   })
   .slice(0, 3);
 }, [categoryTab, pinnedProfileIds, profiles, searchQuery, showOnlyPinned]);

 const remainingProfiles = useMemo(() => {
  const hiddenIds = new Set<string>([
   ...pinnedProfiles.map((profile) => profile.id),
   ...recentProfiles.map((profile) => profile.id),
  ]);

  return sortedAndFilteredProfiles.filter((profile) => !hiddenIds.has(profile.id));
 }, [pinnedProfiles, recentProfiles, sortedAndFilteredProfiles]);

   const showRecentSection = recentProfiles.length > 0 && !showOnlyPinned;
   const showRemainingSection = remainingProfiles.length > 0;

   const catalogItems = useMemo(() => {
    const items: Array<
     | { type: "heading"; key: string; label: string }
     | { type: "profile"; key: string; profile: Profile; isRecent: boolean }
    > = [];

    if (pinnedProfiles.length > 0) {
     items.push({ type: "heading", key: "heading-pinned", label: "Закрепленные" });
     pinnedProfiles.forEach((profile) => {
      items.push({
       type: "profile",
       key: `pinned-${profile.id}`,
       profile,
       isRecent: false,
      });
     });
    }

    if (showRecentSection) {
     items.push({ type: "heading", key: "heading-recent", label: "Недавние" });
     recentProfiles.forEach((profile) => {
      items.push({
       type: "profile",
       key: `recent-${profile.id}`,
       profile,
       isRecent: true,
      });
     });
    }

    if (showRemainingSection) {
     items.push({ type: "heading", key: "heading-remaining", label: "Остальные" });
     remainingProfiles.forEach((profile) => {
      items.push({
       type: "profile",
       key: `remaining-${profile.id}`,
       profile,
       isRecent: false,
      });
     });
    }

    return items;
   }, [pinnedProfiles, remainingProfiles, recentProfiles, showRecentSection, showRemainingSection]);

   const activeProfilePinned = Boolean(selectedId && pinnedProfileIds.includes(selectedId));

 const categoryCounts: CategoryCounts = {
  all: profiles.length,
  gost: profiles.filter((profile) => profile.category === "gost").length,
  university: profiles.filter((profile) => profile.category === "university").length,
  custom: profiles.filter((profile) => profile.category === "custom").length,
 };

 const activeUtilityMode =
  showComparison || showImportExport || showStatistics || showBulkOperations;

 if (loading) {
  return (
   <AppPageLayout title="Профили оформления" contentClassName="gap-4 md:gap-6">
    <Card className={cn(pagePanelClass, "rounded-[2rem]")}>
     <CardContent className="flex min-h-[360px] items-center justify-center p-6">
      <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
     </CardContent>
    </Card>
   </AppPageLayout>
  );
 }

 return (
  <TooltipProvider>
   <AppPageLayout title="Профили оформления" contentClassName="gap-4 md:gap-6">
    <Card
     className={cn(
      pagePanelClass,
      "overflow-hidden rounded-[1.75rem] border-border bg-card",
     )}
    >
     <CardContent className="flex flex-col gap-6 p-6 md:p-7 xl:flex-row xl:items-center xl:justify-between">
      <div className="max-w-3xl space-y-3">
       <p className="text-[11px] font-semibold uppercase tracking-[0.15em] text-muted-foreground">
        Библиотека профилей
       </p>
       <h1 className="max-w-3xl text-2xl font-semibold tracking-[-0.03em] text-foreground md:text-3xl">
        Профили оформления в спокойном и рабочем формате.
       </h1>
       <p className="max-w-2xl text-sm leading-6 text-muted-foreground md:text-base">
        Выберите готовый ГОСТ или профиль вуза, сравните настройки и при необходимости
        создайте аккуратную пользовательскую версию.
       </p>
       <div className="flex flex-wrap items-center gap-2">
        <Badge
         variant="outline"
         className="rounded-full border-border bg-[rgba(28,28,28,0.03)] px-3 py-1 text-xs font-semibold text-muted-foreground"
        >
         <ShieldCheck className="mr-1 h-3.5 w-3.5" />
         {categoryCounts.gost} ГОСТ
        </Badge>
        <Badge
         variant="outline"
         className="rounded-full border-border bg-[rgba(28,28,28,0.03)] px-3 py-1 text-xs font-semibold text-muted-foreground"
        >
         <School className="mr-1 h-3.5 w-3.5" />
         {categoryCounts.university} Университет
        </Badge>
        <Badge
         variant="outline"
         className="rounded-full border-border bg-[rgba(28,28,28,0.03)] px-3 py-1 text-xs font-semibold text-muted-foreground"
        >
         <FolderKanban className="mr-1 h-3.5 w-3.5" />
         {categoryCounts.custom} Пользовательские
        </Badge>
       </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 xl:max-w-[420px] xl:justify-end">
       <DropdownMenu>
        <DropdownMenuTrigger asChild>
         <Button
          variant="outline"
          className="rounded-full px-4"
          data-testid="profiles-tools-menu"
         >
          <MoreVertical className="h-4 w-4" />
          Инструменты
         </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-64">
         <DropdownMenuLabel>Операции с профилями</DropdownMenuLabel>
         <DropdownMenuSeparator />
         <DropdownMenuItem onClick={handleShowComparison} data-testid="profiles-compare-button">
          <ArrowRightLeft className="h-4 w-4" />
          Сравнить профили
         </DropdownMenuItem>
         <DropdownMenuItem
          onClick={handleShowImportExport}
          data-testid="profiles-import-export-button"
         >
          <FileDown className="h-4 w-4" />
          Импорт и экспорт
         </DropdownMenuItem>
         <DropdownMenuItem onClick={handleShowStatistics} data-testid="profiles-statistics-button">
          <BarChart3 className="h-4 w-4" />
          Статистика
         </DropdownMenuItem>
         <DropdownMenuItem onClick={handleShowBulkOperations} data-testid="profiles-bulk-button">
          <LayoutList className="h-4 w-4" />
          Массовые операции
         </DropdownMenuItem>
        </DropdownMenuContent>
       </DropdownMenu>
       <Button
        id="create-profile-btn"
        data-testid="create-profile-btn"
        onClick={() => handleCreateStart()}
        disabled={isCreating}
        className="rounded-full px-5 font-semibold"
       >
        <Plus className="h-4 w-4" />
        Создать профиль
       </Button>
      </div>
     </CardContent>
    </Card>

    <div className="grid min-h-0 gap-4 lg:grid-cols-[300px_minmax(0,1fr)] xl:grid-cols-[320px_minmax(0,1fr)]">
     <Card className={cn(pagePanelClass, "min-h-[480px] rounded-[2rem]")}>
      <CardHeader className="pb-4">
       <div className="flex items-center justify-between gap-3">
        <div>
         <CardTitle className="text-lg font-semibold tracking-[-0.03em]">
          Каталог профилей
         </CardTitle>
         <CardDescription>Фильтруйте и выбирайте активный шаблон.</CardDescription>
        </div>
        <Badge
         variant="secondary"
         className="rounded-full border border-border bg-muted/30 px-2.5 py-1 text-xs text-muted-foreground"
        >
         {sortedAndFilteredProfiles.length}
        </Badge>
       </div>
      </CardHeader>
      <CardContent className="flex h-full min-h-0 flex-col gap-4">
       <Tabs
        value={categoryTab}
        onValueChange={(value) => setCategoryTab(value as typeof categoryTab)}
       >
        <TabsList className="grid w-full grid-cols-3 rounded-2xl border border-border bg-muted/30 p-1">
         <TabsTrigger value="all" className="rounded-xl">
          Все {categoryCounts.all}
         </TabsTrigger>
         <TabsTrigger value="gost" className="rounded-xl">
          ГОСТ
         </TabsTrigger>
         <TabsTrigger value="university" className="rounded-xl">
          ВУЗы
         </TabsTrigger>
        </TabsList>
       </Tabs>

       <SearchField
        value={searchQuery}
        onChange={setSearchQuery}
        onSearch={() => undefined}
        placeholder="Поиск профилей..."
        buttonLabel="Поиск"
        inputClassName="h-11 rounded-2xl border-border bg-card text-foreground placeholder:text-muted-foreground"
        buttonClassName="h-11 rounded-2xl px-4"
       />

        <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-2">
         <Select value={sortMode} onValueChange={(value) => setSortMode(value as ProfileSortMode)}>
          <SelectTrigger className="h-10 rounded-2xl border-border bg-card">
           <SelectValue placeholder="Сортировка" />
          </SelectTrigger>
          <SelectContent>
           <SelectItem value="updated_desc">Сначала новые</SelectItem>
           <SelectItem value="name_asc">Имя: А-Я</SelectItem>
           <SelectItem value="name_desc">Имя: Я-А</SelectItem>
           <SelectItem value="category">По категории</SelectItem>
          </SelectContent>
         </Select>
         <Button
          variant={showOnlyPinned ? "secondary" : "outline"}
          size="sm"
          className="h-10 rounded-2xl px-3"
          onClick={() => setShowOnlyPinned((previous) => !previous)}
         data-testid="profiles-show-pinned-toggle"
         >
          <Pin className="h-4 w-4" />
          Закрепл.
         </Button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
           variant={compactCatalog ? "secondary" : "outline"}
           size="sm"
           className="h-9 rounded-xl"
           onClick={() => setCompactCatalog((previous) => !previous)}
           data-testid="profiles-compact-toggle"
          >
           {compactCatalog ? "Обычный список" : "Компактный список"}
          </Button>
         <Button
          variant="outline"
          size="sm"
          className="h-9 rounded-xl"
          onClick={toggleActiveProfilePin}
          disabled={!selectedId}
           data-testid="profiles-pin-active-toggle"
         >
          <Pin className="h-4 w-4" />
          {activeProfilePinned ? "Открепить активный" : "Закрепить активный"}
         </Button>
         {pinnedProfileIds.length > 0 ? (
          <Button
           variant="outline"
           size="sm"
           className="h-9 rounded-xl"
           onClick={clearPinnedProfiles}
            data-testid="profiles-clear-pinned"
          >
           Очистить закрепленные
          </Button>
         ) : null}
        </div>

       <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto pr-1">
        {catalogItems.map((item, index) => {
         if (item.type === "heading") {
          return (
           <div
            key={item.key}
            data-testid={`profiles-section-${item.key}`}
            className="px-1 pt-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground"
           >
            {item.label}
           </div>
          );
         }

         const profile = item.profile;
         const isActive = selectedId === profile.id && !isCreating;
         const isPinned = pinnedProfileIds.includes(profile.id);
         const pinnedIndex = pinnedProfileIds.indexOf(profile.id);
         const canMovePinnedUp = isPinned && pinnedIndex > 0;
         const canMovePinnedDown = isPinned && pinnedIndex < pinnedProfileIds.length - 1;

         return (
          <motion.div
           key={item.key}
           initial={{ opacity: 0, x: -4 }}
           animate={{ opacity: 1, x: 0 }}
           transition={{ delay: index * 0.012, duration: 0.16 }}
           data-testid={`profile-row-${profile.id}`}
           className={cn(
            "group flex items-start gap-2 rounded-2xl border transition-colors",
            compactCatalog ? "p-1.5" : "p-2",
            isActive
             ? "border-border bg-muted/25"
             : "border-transparent bg-card hover:border-border hover:bg-muted/15",
           )}
          >
           <button
            type="button"
            onClick={() => {
             setSelectedId(profile.id);
             setIsCreating(false);
            }}
            data-testid={`profile-select-${profile.id}`}
            className={cn(
             "flex min-w-0 flex-1 items-start gap-3 rounded-xl text-left",
             compactCatalog ? "p-0.5" : "p-1",
            )}
           >
            <div
             className={cn(
              "mt-0.5 flex shrink-0 items-center justify-center rounded-xl border border-border bg-card text-muted-foreground",
              compactCatalog ? "h-8 w-8" : "h-9 w-9",
             )}
            >
             {getCategoryIcon(profile.category, "h-4 w-4")}
            </div>
            <div className="min-w-0 flex-1">
             <div className="flex items-start gap-2">
              <p className="truncate text-sm font-semibold text-foreground">{profile.name}</p>
              {isPinned ? <Pin className="mt-0.5 h-4 w-4 shrink-0 text-primary" /> : null}
              {profile.is_system ? (
               <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
              ) : null}
             </div>
             <p className="truncate text-xs text-muted-foreground">
              {item.isRecent
               ? "Недавно обновлен"
               : profile.university || profile.version || "Без доп. метаданных"}
             </p>
               {profile.description && !compactCatalog ? (
              <p className="mt-2 line-clamp-2 text-xs leading-5 text-muted-foreground">
               {profile.description}
              </p>
             ) : null}
            </div>
           </button>

           <div className="flex shrink-0 items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
            <Tooltip>
             <TooltipTrigger asChild>
              <Button
               variant="ghost"
               size="icon"
               className="h-8 w-8"
               onClick={(event) => {
                event.stopPropagation();
                void handleDuplicateById(profile.id);
               }}
               aria-label={`Дублировать ${profile.name}`}
              >
               <Copy className="h-4 w-4" />
              </Button>
             </TooltipTrigger>
             <TooltipContent>Дублировать</TooltipContent>
            </Tooltip>

            {isPinned ? (
             <>
              <Tooltip>
               <TooltipTrigger asChild>
                <Button
                 variant="ghost"
                 size="icon"
                 className="h-8 w-8"
                 disabled={!canMovePinnedUp}
                 onClick={(event) => {
                  event.stopPropagation();
                  movePinnedProfile(profile.id, "up");
                 }}
                 data-testid={`profile-pin-up-${profile.id}`}
                 aria-label={`Поднять ${profile.name}`}
                >
                 <ChevronUp className="h-4 w-4" />
                </Button>
               </TooltipTrigger>
               <TooltipContent>Выше в закрепленных</TooltipContent>
              </Tooltip>
              <Tooltip>
               <TooltipTrigger asChild>
                <Button
                 variant="ghost"
                 size="icon"
                 className="h-8 w-8"
                 disabled={!canMovePinnedDown}
                 onClick={(event) => {
                  event.stopPropagation();
                  movePinnedProfile(profile.id, "down");
                 }}
                 data-testid={`profile-pin-down-${profile.id}`}
                 aria-label={`Опустить ${profile.name}`}
                >
                 <ChevronDown className="h-4 w-4" />
                </Button>
               </TooltipTrigger>
               <TooltipContent>Ниже в закрепленных</TooltipContent>
              </Tooltip>
             </>
            ) : null}

            <Tooltip>
             <TooltipTrigger asChild>
              <Button
               variant="ghost"
               size="icon"
               className="h-8 w-8"
               onClick={(event) => {
                event.stopPropagation();
                togglePinProfile(profile.id);
               }}
               data-testid={`profile-pin-toggle-${profile.id}`}
               aria-label={isPinned ? `Открепить ${profile.name}` : `Закрепить ${profile.name}`}
              >
               <Pin className={cn("h-4 w-4", isPinned ? "text-primary" : "text-muted-foreground")} />
              </Button>
             </TooltipTrigger>
             <TooltipContent>{isPinned ? "Открепить" : "Закрепить"}</TooltipContent>
            </Tooltip>

            {!profile.is_system ? (
             <Tooltip>
              <TooltipTrigger asChild>
               <Button
                variant="ghost"
                size="icon"
                className="h-8 w-8"
                onClick={(event) => {
                 event.stopPropagation();
                 setSelectedId(profile.id);
                 setPendingNavigationMode({
                  mode: "edit",
                  profileId: profile.id,
                  source: "profiles-list",
                 });
                }}
                aria-label={`Редактировать ${profile.name}`}
               >
                <Pencil className="h-4 w-4" />
               </Button>
              </TooltipTrigger>
              <TooltipContent>Редактировать</TooltipContent>
             </Tooltip>
            ) : null}
           </div>
          </motion.div>
         );
        })}

        {!sortedAndFilteredProfiles.length ? (
         <div className="flex flex-1 flex-col items-center justify-center gap-4 rounded-2xl border border-dashed border-border bg-card p-6 text-center">
          <p className="text-sm text-muted-foreground">
           {showOnlyPinned
            ? "Нет закрепленных профилей для текущего фильтра."
            : "По этому фильтру профили не найдены."}
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2">
           <Button
            variant="outline"
            size="sm"
            onClick={() => {
             setCategoryTab("all");
             setSearchQuery("");
             setShowOnlyPinned(false);
            }}
           >
            {showOnlyPinned ? "Показать все" : "Сбросить фильтры"}
           </Button>
           <Button size="sm" onClick={() => handleCreateStart()}>
            <Plus className="h-4 w-4" />
            Создать профиль
           </Button>
          </div>
         </div>
        ) : null}
       </div>
      </CardContent>
     </Card>

     <div className="min-h-0">
      {entryContext && !activeUtilityMode ? (
       <Card className={cn(pagePanelClass, "mb-4 rounded-[1.75rem]")}>
        <CardContent className="flex items-start gap-3 p-4">
         <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-accent">
          <AlertCircle className="h-4 w-4 text-muted-foreground" />
         </div>
         <p className="text-sm leading-6 text-foreground">{entryContext.message}</p>
        </CardContent>
       </Card>
      ) : null}

      <AnimatePresence mode="wait">
       {showComparison ? (
        <motion.div
         key="comparison"
         initial={{ opacity: 0, x: 18 }}
         animate={{ opacity: 1, x: 0 }}
         exit={{ opacity: 0, x: -18 }}
        >
         <ProfileComparison profiles={profiles} onClose={() => setShowComparison(false)} />
        </motion.div>
       ) : showImportExport ? (
        <motion.div
         key="import-export"
         initial={{ opacity: 0, x: 18 }}
         animate={{ opacity: 1, x: 0 }}
         exit={{ opacity: 0, x: -18 }}
        >
         <ProfileImportExport
          profiles={profiles}
          onImport={handleImportSuccess}
          onRefresh={fetchProfiles}
          onClose={() => setShowImportExport(false)}
         />
        </motion.div>
       ) : showStatistics ? (
        <motion.div
         key="statistics"
         initial={{ opacity: 0, x: 18 }}
         animate={{ opacity: 1, x: 0 }}
         exit={{ opacity: 0, x: -18 }}
        >
         <ProfileStatistics profiles={profiles} onClose={() => setShowStatistics(false)} />
        </motion.div>
       ) : showBulkOperations ? (
        <motion.div
         key="bulk"
         initial={{ opacity: 0, x: 18 }}
         animate={{ opacity: 1, x: 0 }}
         exit={{ opacity: 0, x: -18 }}
        >
         <ProfileBulkOperations
          profiles={profiles}
          onClose={() => setShowBulkOperations(false)}
          onRefresh={fetchProfiles}
         />
        </motion.div>
       ) : isCreating || isEditing ? (
        <motion.div
         key="editor"
         initial={{ opacity: 0, x: 18 }}
         animate={{ opacity: 1, x: 0 }}
         exit={{ opacity: 0, x: -18 }}
        >
         <ProfileEditor
          initialData={isEditing ? profileData : editorSeed}
          onSave={handleSave}
          onCancel={handleCancel}
         />
        </motion.div>
       ) : loadingDetails || !profileData ? (
        <motion.div
         key="loading"
         initial={{ opacity: 0 }}
         animate={{ opacity: 1 }}
         exit={{ opacity: 0 }}
        >
         <Card className={cn(pagePanelClass, "rounded-[2rem]")}>
          <CardContent className="flex min-h-[420px] flex-col items-center justify-center gap-4 p-6 text-center">
           {loadingDetails ? (
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
           ) : error ? (
            <>
             <AlertCircle className="h-8 w-8 text-destructive" />
             <div>
              <p className="text-lg font-semibold text-destructive">{error}</p>
              <p className="mt-2 text-sm text-muted-foreground">
               Не удалось показать детали профиля.
              </p>
             </div>
             {selectedId ? (
              <Button
               variant="outline"
               onClick={() => fetchProfileDetails(selectedId)}
              >
               Повторить
              </Button>
             ) : null}
            </>
           ) : (
            <>
             <Ruler className="h-8 w-8 text-muted-foreground" />
             <p className="text-sm text-muted-foreground">
              Выберите профиль из списка слева.
             </p>
            </>
           )}
          </CardContent>
         </Card>
        </motion.div>
       ) : (
        <motion.div
         key={selectedId}
         initial={{ opacity: 0, y: 8 }}
         animate={{ opacity: 1, y: 0 }}
         exit={{ opacity: 0, y: -8 }}
         transition={{ duration: 0.18, ease: "easeOut" }}
         className="space-y-4"
        >
         <Card className={cn(pagePanelClass, "rounded-[1.75rem]")}>
          <CardContent className="flex flex-col gap-5 p-6 md:flex-row md:items-start md:justify-between">
           <div className="max-w-3xl">
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
             Активный профиль
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-[-0.03em] text-foreground md:text-[2rem]">
             {profileData.name}
            </h2>
            {profileData.description ? (
             <p className="mt-3 text-sm leading-6 text-muted-foreground md:text-base">
              {profileData.description}
             </p>
            ) : null}
            <div className="mt-4 flex flex-wrap gap-2">
             <Badge variant="outline" className="rounded-full px-3 py-1">
              {getCategoryLabel(profileData.category)}
             </Badge>
             {profileData.university ? (
              <Badge variant="outline" className="rounded-full px-3 py-1">
               {profileData.university}
              </Badge>
             ) : null}
             {profileData.extends ? (
              <Badge variant="outline" className="rounded-full px-3 py-1">
               Наследует: {profileData.extends}
              </Badge>
             ) : null}
            </div>
           </div>
           <div className="flex flex-wrap gap-2">
            <Tooltip>
             <TooltipTrigger asChild>
              <Button variant="outline" size="icon" onClick={handleDuplicate}>
               <Copy className="h-4 w-4" />
              </Button>
             </TooltipTrigger>
             <TooltipContent>Дублировать</TooltipContent>
            </Tooltip>
            {!profileData.is_system ? (
             <>
              <Tooltip>
               <TooltipTrigger asChild>
                <Button variant="outline" size="icon" onClick={handleEditStart}>
                 <Pencil className="h-4 w-4" />
                </Button>
               </TooltipTrigger>
               <TooltipContent>Редактировать</TooltipContent>
              </Tooltip>
              <Tooltip>
               <TooltipTrigger asChild>
                <Button
                 variant="destructive"
                 size="icon"
                 onClick={() => setDeleteDialogOpen(true)}
                >
                 <Trash2 className="h-4 w-4" />
                </Button>
               </TooltipTrigger>
               <TooltipContent>Удалить</TooltipContent>
              </Tooltip>
             </>
            ) : null}
           </div>
          </CardContent>
         </Card>
         <Card className={cn(pagePanelClass, "rounded-[1.75rem]")}>
          <CardContent className="flex flex-col gap-4 p-5 md:p-6">
           <Tabs value={detailTab} onValueChange={(value) => setDetailTab(value as DetailTab)}>
            <TabsList className="grid w-full grid-cols-3 rounded-2xl border border-border bg-muted/30 p-1">
             <TabsTrigger value="overview" className="rounded-xl">
              Обзор
             </TabsTrigger>
             <TabsTrigger value="rules" className="rounded-xl">
              Правила
             </TabsTrigger>
             <TabsTrigger value="diagnostics" className="rounded-xl">
              Диагностика
             </TabsTrigger>
            </TabsList>
           </Tabs>

           {detailTab === "overview" ? (
            <div className="space-y-4">
             <div className="rounded-2xl border border-border bg-muted/15 p-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
               Краткий обзор
              </p>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
               Здесь остаются только имя, назначение и быстрые действия. Подробности перенесены
               во вкладки Правила и Диагностика.
              </p>
             </div>

             <div className="space-y-3 rounded-2xl border border-border bg-background p-4">
              <div className="flex flex-wrap gap-2">
               <Badge variant="outline" className="rounded-full px-3 py-1">
                {getCategoryLabel(profileData.category)}
               </Badge>
               {profileData.university ? (
                <Badge variant="outline" className="rounded-full px-3 py-1">
                 {profileData.university}
                </Badge>
               ) : null}
               {profileData.extends ? (
                <Badge variant="outline" className="rounded-full px-3 py-1">
                 Наследует: {profileData.extends}
                </Badge>
               ) : null}
              </div>
              {entryContext ? (
               <p className="text-sm leading-6 text-muted-foreground">{entryContext.message}</p>
              ) : null}
             </div>
            </div>
           ) : null}

           {detailTab === "rules" ? (
            <div className="space-y-4">
             <RuleCard
              title="Шрифт и текст"
              icon={<Type className="h-4 w-4" />}
              delay={0.05}
              collapsible
              isOpen={Boolean(openRuleCards.font)}
              onToggle={() => toggleRuleCard("font")}
             >
              <RuleItem label="Гарнитура" value={profileData.rules.font.name} />
              <RuleItem label="Размер" value={`${profileData.rules.font.size} пт`} />
              <RuleItem
               label="Цвет"
               value={
                profileData.rules.font.color === "000000"
                 ? "Чёрный"
                 : profileData.rules.font.color
               }
              />
              <Separator className="my-1" />
              <RuleItem label="Межстрочный" value={`${profileData.rules.line_spacing}x`} />
              <RuleItem
               label="Отступ первой строки"
               value={`${profileData.rules.first_line_indent} см`}
              />
              <RuleItem
               label="Выравнивание"
               value={getAlignmentLabel(profileData.rules.paragraph_alignment)}
              />
             </RuleCard>

             <RuleCard
              title="Поля страницы"
              icon={<Ruler className="h-4 w-4" />}
              delay={0.1}
              collapsible
              isOpen={Boolean(openRuleCards.margins)}
              onToggle={() => toggleRuleCard("margins")}
             >
              <RuleItem label="Левое" value={`${profileData.rules.margins.left} см`} />
              <RuleItem label="Правое" value={`${profileData.rules.margins.right} см`} />
              <RuleItem label="Верхнее" value={`${profileData.rules.margins.top} см`} />
              <RuleItem label="Нижнее" value={`${profileData.rules.margins.bottom} см`} />
             </RuleCard>

             <RuleCard
              title="Заголовки"
              icon={<ListTree className="h-4 w-4" />}
              delay={0.15}
              collapsible
              isOpen={Boolean(openRuleCards.headings)}
              onToggle={() => toggleRuleCard("headings")}
             >
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-primary">
               Уровень 1
              </p>
              <RuleItem label="Размер" value={`${profileData.rules.headings.h1.font_size} пт`} />
              <RuleItem
               label="Выравнивание"
               value={getAlignmentLabel(profileData.rules.headings.h1.alignment)}
              />
              <RuleItem
               label="Интервал после"
               value={`${profileData.rules.headings.h1.space_after || 0} пт`}
              />
              <Separator className="my-1" />
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-primary">
               Уровень 2
              </p>
              <RuleItem label="Размер" value={`${profileData.rules.headings.h2.font_size} пт`} />
              <RuleItem
               label="Отступ"
               value={`${profileData.rules.headings.h2.first_line_indent || 0} см`}
              />
             </RuleCard>

             <RuleCard
              title="Таблицы и подписи"
              icon={<Table2 className="h-4 w-4" />}
              delay={0.2}
              collapsible
              isOpen={Boolean(openRuleCards.tables)}
              onToggle={() => toggleRuleCard("tables")}
             >
              <RuleItem
               label="Шрифт таблиц"
               value={`${profileData.rules.tables.font_size} пт`}
              />
              <RuleItem
               label="Интервал таблиц"
               value={`${profileData.rules.tables.line_spacing}x`}
              />
              <Separator className="my-1" />
              <RuleItem
               label="Шрифт подписей"
               value={`${profileData.rules.captions.font_size} пт`}
              />
              <RuleItem
               label="Разделитель"
               value={`"${profileData.rules.captions.separator}"`}
              />
              <RuleItem
               label="Выравнивание"
               value={getAlignmentLabel(profileData.rules.captions.alignment)}
              />
             </RuleCard>

             <RuleCard
              title="Списки и сноски"
              icon={<LayoutList className="h-4 w-4" />}
              delay={0.25}
              collapsible
              isOpen={Boolean(openRuleCards.lists)}
              onToggle={() => toggleRuleCard("lists")}
             >
              <RuleItem
               label="Шрифт списков"
               value={`${profileData.rules.lists.font_size} пт`}
              />
              <RuleItem
               label="Отступ слева"
               value={`${profileData.rules.lists.left_indent} см`}
              />
              <Separator className="my-1" />
              <RuleItem
               label="Шрифт сносок"
               value={`${profileData.rules.footnotes.font_size} пт`}
              />
              <RuleItem
               label="Интервал сносок"
               value={`${profileData.rules.footnotes.line_spacing}x`}
              />
             </RuleCard>

             {profileData.rules.bibliography ? (
              <RuleCard
               title="Библиография"
               icon={<BookMarked className="h-4 w-4" />}
               delay={0.3}
               collapsible
               isOpen={Boolean(openRuleCards.bibliography)}
               onToggle={() => toggleRuleCard("bibliography")}
              >
               <RuleItem
                label="Стиль"
                value={
                 profileData.rules.bibliography.style === "gost"
                  ? "ГОСТ"
                  : profileData.rules.bibliography.style
                }
               />
               <RuleItem
                label="Размер шрифта"
                value={`${profileData.rules.bibliography.font_size || 14} пт`}
               />
               <RuleItem
                label="Сортировка"
                value={
                 profileData.rules.bibliography.sort_order === "alphabetical"
                  ? "По алфавиту"
                  : profileData.rules.bibliography.sort_order
                }
               />
               <Separator className="my-1" />
               <RuleItem
                label="Мин. источников"
                value={profileData.rules.bibliography.min_sources || 15}
               />
               <RuleItem
                label="Макс. возраст"
                value={`${profileData.rules.bibliography.max_age_years || 5} лет`}
               />
              </RuleCard>
             ) : null}

             <RuleCard
              title="Структура"
              icon={<FileText className="h-4 w-4" />}
              delay={0.35}
              collapsible
              isOpen={Boolean(openRuleCards.structure)}
              onToggle={() => toggleRuleCard("structure")}
             >
              <p className="text-sm text-muted-foreground">Обязательные разделы:</p>
              <div className="flex flex-wrap gap-2">
               {profileData.rules.required_sections.map((section, index) => (
                <Badge
                 key={`${section}-${index}`}
                 variant="outline"
                 className="rounded-xl px-3 py-1 text-xs font-medium"
                >
                 {section}
                </Badge>
               ))}
              </div>
             </RuleCard>
            </div>
           ) : null}

           {detailTab === "diagnostics" ? (
            <div className="space-y-4">
             <ProfileValidation profileId={selectedId!} profileName={profileData.name} />
             <ProfileHistory
              profileId={selectedId!}
              profileName={profileData.name}
              isSystemProfile={profileData.is_system || false}
              onRestore={() => fetchProfileDetails(selectedId!)}
             />
            </div>
           ) : null}
          </CardContent>
         </Card>
        </motion.div>
       )}
      </AnimatePresence>
     </div>
    </div>

    <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
     <DialogContent>
      <DialogHeader>
       <DialogTitle>Удалить профиль?</DialogTitle>
       <DialogDescription>
        Вы действительно хотите удалить профиль "{profileData?.name}"? Это действие нельзя
        отменить.
       </DialogDescription>
      </DialogHeader>
      <DialogFooter>
       <Button variant="outline" onClick={() => setDeleteDialogOpen(false)}>
        Отмена
       </Button>
       <Button variant="destructive" onClick={handleDeleteConfirm}>
        Удалить
       </Button>
      </DialogFooter>
     </DialogContent>
    </Dialog>
   </AppPageLayout>
  </TooltipProvider>
 );
};

export default ProfilesPage;

