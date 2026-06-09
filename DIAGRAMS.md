# CURSA — Полный набор схем и диаграмм

---

## 1. ER-диаграмма базы данных

```mermaid
erDiagram
    USER {
        int id PK
        string email UK
        string password_hash
        string first_name
        string last_name
        string organization
        enum role "GUEST|USER|PRO|TEAM|ENTERPRISE|ADMIN"
        bool is_email_verified
        string email_verification_token
        string totp_secret
        json backup_codes
        bool totp_enabled
        datetime created_at
        datetime updated_at
    }

    DOCUMENT {
        int id PK
        int user_id FK
        string filename
        string original_filename
        string file_path
        enum status "UPLOADED|CHECKING|CHECKED|CORRECTING|CORRECTED|ERROR"
        string profile_id
        json check_results
        int total_issues_count
        float completion_percentage
        json correction_results
        string corrected_filename
        string report_filename
        string celery_task_id
        datetime created_at
        datetime updated_at
    }

    USER ||--o{ DOCUMENT : "uploads"
```

---

## 2. Архитектура системы (высокий уровень)

```mermaid
graph TB
    subgraph CLIENT["Клиент"]
        Browser["Браузер (React 19 + TS)"]
    end

    subgraph BACKEND["Backend (Flask / Python 3.11)"]
        API["REST API (Flask Blueprints)"]
        WS["WebSocket (Flask-SocketIO)"]
        Services["Сервисы (бизнес-логика)"]
        Validators["Валидаторы (15+ модулей)"]
        Correctors["Корректоры (многопроходные)"]
        Models["ORM Модели (SQLAlchemy)"]
    end

    subgraph ASYNC["Асинхронная обработка"]
        Celery["Celery Worker (очередь задач)"]
        Redis["Redis (брокер / кэш)"]
    end

    subgraph STORAGE["Хранилище"]
        DB[("PostgreSQL (production)")]
        SQLite[("SQLite (разработка)")]
        Files["Файловая система (uploads / corrections / reports)"]
    end

    subgraph EXTERNAL["Внешние сервисы"]
        SendGrid["SendGrid (email)"]
    end

    Browser -->|"HTTPS REST"| API
    Browser -->|"WSS"| WS
    API --> Services
    WS --> Services
    Services --> Validators
    Services --> Correctors
    Services --> Models
    Models --> DB
    Models --> SQLite
    Services --> Files
    API --> Celery
    Celery --> Redis
    Celery --> Services
    Services --> SendGrid
```

---

## 3. Схема развёртывания (Deployment)

```mermaid
graph TB
    subgraph INTERNET["Интернет"]
        User["Пользователь"]
    end

    subgraph CDN["CDN / Nginx"]
        Nginx["Nginx (reverse proxy + static)"]
    end

    subgraph APP["Сервер приложений"]
        Gunicorn["Gunicorn / Eventlet (WSGI server)"]
        Flask["Flask Application"]
    end

    subgraph WORKERS["Worker-серверы"]
        CeleryW1["Celery Worker 1 (doc processing)"]
        CeleryW2["Celery Worker 2 (email tasks)"]
        CeleryBeat["Celery Beat (scheduled tasks)"]
    end

    subgraph DATA["Слой данных"]
        PG[("PostgreSQL 15 Primary")]
        PGR[("PostgreSQL Read Replica")]
        RedisM["Redis Master (broker + blacklist)"]
        RedisS["Redis Slave (cache)"]
    end

    subgraph STORAGE2["Хранилище файлов"]
        LocalFS["Локальная ФС /static/uploads /static/corrections /static/reports"]
    end

    subgraph MONITORING["Мониторинг"]
        Prometheus["Prometheus (/api/metrics)"]
        Grafana["Grafana (дашборды)"]
    end

    User -->|"HTTPS :443"| Nginx
    Nginx -->|"proxy_pass :5000"| Gunicorn
    Nginx -->|"static files"| LocalFS
    Gunicorn --> Flask
    Flask --> PG
    Flask --> RedisM
    Flask -->|"publish tasks"| RedisM
    CeleryW1 -->|"consume"| RedisM
    CeleryW2 -->|"consume"| RedisM
    CeleryBeat --> RedisM
    CeleryW1 --> PG
    PG -->|"replication"| PGR
    RedisM -->|"replication"| RedisS
    Flask --> LocalFS
    Flask --> Prometheus
    Prometheus --> Grafana
```

---

## 4. Поток аутентификации — Email/Password + JWT

```mermaid
flowchart TD
    A([Пользователь]) --> B["POST /api/auth/register {email, password, first_name}"]
    B --> C{Валидация входных данных}
    C -->|Ошибка| D["400 Bad Request"]
    C -->|OK| E["Создать User (role=USER, is_email_verified=false)"]
    E --> F["Генерировать токен верификации (Redis, TTL 24h)"]
    F --> G["Отправить email (SendGrid / SMTP)"]
    G --> H["Вернуть JWT (access + refresh)"]

    A --> I["POST /api/auth/login {email, password}"]
    I --> J{Найти User по email}
    J -->|Не найден| K["401 Unauthorized"]
    J -->|Найден| L{Проверить password_hash}
    L -->|Неверный| K
    L -->|OK| M{2FA включён?}
    M -->|Да| N["Запросить TOTP код"]
    N --> O{Проверить TOTP}
    O -->|Неверный| P["401 Invalid 2FA"]
    O -->|OK| Q
    M -->|Нет| Q["Сгенерировать JWT access (1ч) + refresh (30д)"]
    Q --> R["200 OK + tokens"]

    A --> S["GET /api/auth/me (Bearer: access_token)"]
    S --> T{Проверить JWT + blacklist Redis}
    T -->|Истёк / blacklist| U["401 Unauthorized"]
    T -->|OK| V["200 OK + user data"]

    A --> W["POST /api/auth/logout"]
    W --> X["Добавить JTI в blacklist (Redis, TTL до истечения)"]
    X --> Y["204 No Content"]

    style D fill:#f44,color:#fff
    style K fill:#f44,color:#fff
    style P fill:#f44,color:#fff
    style U fill:#f44,color:#fff
    style H fill:#4a4,color:#fff
    style R fill:#4a4,color:#fff
    style V fill:#4a4,color:#fff
    style Y fill:#4a4,color:#fff
```

---

## 5. Поток аутентификации — Email/Password + JWT

```mermaid
sequenceDiagram
    participant User as Пользователь
    participant FE as Frontend (React)
    participant BE as Backend (Flask)
    participant Redis as Redis
    participant SendGrid as Email Service
    participant DB as PostgreSQL

    User->>FE: Ввести email и пароль
    FE->>BE: POST /api/auth/register {email, password, first_name}
    BE->>DB: Создать User (role=USER, is_email_verified=false)
    BE->>Redis: Создать токен верификации (TTL 24h)
    BE->>SendGrid: Отправить email подтверждения
    BE-->>FE: 201 Created + JWT (access + refresh)

    User->>FE: Нажать "Войти"
    FE->>BE: POST /api/auth/login {email, password}
    BE->>DB: Найти User по email
    BE->>BE: Проверить password_hash
    alt Email не подтверждён
        BE-->>FE: 401 Email не подтвержден
    else Неверный пароль
        BE-->>FE: 401 Неверный email или пароль
    else Успешный вход
        BE-->>FE: 200 OK + JWT (access + refresh)
        FE->>FE: Сохранить токены в localStorage
        FE-->>User: Показать Dashboard
    end
```

---

## 6. Поток аутентификации — 2FA (TOTP)

```mermaid
flowchart TD
    subgraph SETUP["Настройка 2FA"]
        A1["GET /api/auth/2fa/setup"] --> B1["Генерировать TOTP secret (pyotp.random_base32)"]
        B1 --> C1["Сохранить secret во User.totp_secret (temp)"]
        C1 --> D1["Вернуть QR-код URL + secret для ручного ввода"]
        D1 --> E1["Пользователь сканирует QR (приложение-аутентификатор)"]
        E1 --> F1["POST /api/auth/2fa/enable {totp_code}"]
        F1 --> G1{Проверить TOTP}
        G1 -->|Неверный| H1["400 Invalid Code"]
        G1 -->|OK| I1["User.totp_enabled = True"]
        I1 --> J1["Генерировать 10 backup codes (sha256-хэшированные)"]
        J1 --> K1["Вернуть backup codes (показать единожды!)"]
    end

    subgraph LOGIN["Вход с 2FA"]
        A2["POST /api/auth/login"] --> B2{Пароль верен?}
        B2 -->|Нет| C2["401"]
        B2 -->|Да| D2{totp_enabled?}
        D2 -->|Нет| E2["Вернуть JWT"]
        D2 -->|Да| F2["Запросить TOTP/backup code"]
        F2 --> G2["POST /api/auth/2fa/verify {code}"]
        G2 --> H2{Тип кода}
        H2 -->|TOTP| I2{pyotp.verify?}
        H2 -->|Backup| J2{Код в backup_codes?}
        I2 -->|OK| K2["Вернуть JWT"]
        I2 -->|Нет| L2["401 Invalid 2FA"]
        J2 -->|OK| M2["Удалить использованный код"]
        M2 --> K2
        J2 -->|Нет| L2
    end

    subgraph DISABLE["Отключение 2FA"]
        A3["POST /api/auth/2fa/disable {password}"] --> B3{Пароль верен?}
        B3 -->|Нет| C3["401"]
        B3 -->|Да| D3["User.totp_enabled = False User.totp_secret = None User.backup_codes = []"]
        D3 --> E3["200 OK"]
    end

    style H1 fill:#f44,color:#fff
    style C2 fill:#f44,color:#fff
    style L2 fill:#f44,color:#fff
    style C3 fill:#f44,color:#fff
```

---

## 7. Поток обработки документа (Upload → Check → Correct → Report)

```mermaid
flowchart TD
    START([Пользователь загружает DOCX]) --> A

    A["POST /api/document/upload {file, profile_id}"] --> B{Валидация файла}
    B -->|Не DOCX / > 50MB| ERR1["400 Invalid File"]
    B -->|OK| C["Создать Document status=UPLOADED"]
    C --> D{Async mode?}
    D -->|Celery| E["Поставить задачу в очередь Redis"]
    D -->|Sync| F

    E --> F["DocumentProcessor .extract_data(docx)"]
    F --> F1["Загрузить python-docx"]
    F1 --> F2["Извлечь параграфы шрифты, отступы"]
    F2 --> F3["Извлечь таблицы изображения, стили"]
    F3 --> F4["Извлечь поля колонтитулы, сноски"]
    F4 --> F5{{"Структурированные данные документа"}}

    F5 --> G["ValidationEngine .validate_document(data, profile)"]
    G --> G1["Загрузить профиль ГОСТ (JSON)"]
    G1 --> G2["Запустить 15+ валидаторов последовательно"]
    G2 --> G3{{"Список нарушений [severity, location, message]"}}
    G3 --> G4["Подсчитать статистику (score, completion_%)"]
    G4 --> H["Обновить Document check_results=JSON status=CHECKED"]
    H --> I{{"Результаты проверки пользователю"}}

    I --> J{Пользователь хочет автоисправление?}
    J -->|Нет| REPORT
    J -->|Да| K

    K["POST /api/document/correct {document_id}"] --> L["DocumentCorrector .correct_multipass(docx)"]
    L --> M["Проход 1: Шрифты Times New Roman 14pt"]
    M --> N["Проход 2: Поля 3/1/2/2 см"]
    N --> O["Проход 3: Интервалы 1.5, отступ 1.25 см"]
    O --> P["Проход 4: Структура заголовки, нумерация"]
    P --> Q["Ре-валидация после каждого прохода"]
    Q --> R{Все проходы выполнены?}
    R -->|Нет| M
    R -->|Да| S["Сохранить исправленный DOCX app/static/corrections/"]
    S --> T["Обновить Document corrected_filename status=CORRECTED"]

    T --> REPORT
    I --> REPORT

    REPORT["POST /api/document/generate-report {document_id}"] --> REP1["Создать DOCX-отчёт (docxtpl)"]
    REP1 --> REP2["Включить: нарушения, исправления, рекомендации"]
    REP2 --> REP3["Сохранить в app/static/reports/"]
    REP3 --> END(["Ссылки для скачивания исправленного файла + отчёта"])

    style ERR1 fill:#f44,color:#fff
    style END fill:#4a4,color:#fff
```

---

## 8. Конвейер валидаторов

```mermaid
flowchart LR
    INPUT{{"Данные документа (extract_data)"}} --> ENGINE

    subgraph ENGINE["ValidationEngine"]
        direction TB
        V1["StructureValidator Структура разделов, оглавление"]
        V2["FontValidator Times New Roman 14pt (код: 12pt)"]
        V3["MarginValidator Поля: лев 3, пр 1, вер 2, ниж 2 (см)"]
        V4["ParagraphValidator Межстрочный 1.5, отступ 1.25 см"]
        V5["HeadingValidator Иерархия, нумерация, оформление"]
        V6["BibliographyValidator ГОСТ Р 7.0.100-2018, указатели источников"]
        V7["TableValidator Структура таблиц, подписи, нумерация"]
        V8["FormulaValidator Формулы, нумерация (Уравнение 1.1)"]
        V9["ImageValidator Изображения, подписи \"Рисунок X\""]
        V10["AppendixValidator Приложения A, Б... структура"]
        V11["AdvancedFormatValidator Комплексное оформление"]
        V12["CrossReferenceValidator Внутренние ссылки, консистентность"]
        V13["HeaderFooterValidator Колонтитулы, номера страниц"]
        V14["FootnoteValidator Сноски, расположение, оформление"]
        V15["PageBreakValidator Разрывы страниц, раздельность глав"]
    end

    ENGINE --> AGG["Агрегация результатов"]
    AGG --> STATS["Статистика: • total_issues • by_severity (ERROR/WARN/INFO) • by_category • completion_% • score_100"]
    STATS --> OUTPUT{{"check_results JSON"}}

    V1 & V2 & V3 & V4 & V5 --> AGG
    V6 & V7 & V8 & V9 & V10 --> AGG
    V11 & V12 & V13 & V14 & V15 --> AGG
```

---

## 9. Многопроходное автоисправление документа

```mermaid
flowchart TD
    START(["Исходный DOCX"]) --> LOAD["Загрузить DOCX python-docx"]
    LOAD --> XML["XMLDocumentEditor Распаковать ZIP → document.xml"]

    XML --> P1

    subgraph PASSES["Многопроходное исправление"]
        P1["Проход 1: ШРИФТЫ • Times New Roman → все параграфы • Размер: 14pt (обычный), 12pt (код) • Жирный/курсив → только заголовки"]
        P1 --> R1["Ре-валидация FontValidator"]
        R1 --> P2

        P2["Проход 2: ПОЛЯ СТРАНИЦЫ • Левое: 3.0 см • Правое: 1.0 см • Верхнее: 2.0 см • Нижнее: 2.0 см"]
        P2 --> R2["Ре-валидация MarginValidator"]
        R2 --> P3

        P3["Проход 3: МЕЖСТРОЧНЫЕ ИНТЕРВАЛЫ • Интервал: 1.5 строки • Отступ первой строки: 1.25 см • Интервал до/после абзаца: 0"]
        P3 --> R3["Ре-валидация ParagraphValidator"]
        R3 --> P4

        P4["Проход 4: СТРУКТУРА • Нумерация разделов (1, 1.1, 1.1.1) • Иерархия заголовков • Оглавление (при необходимости)"]
        P4 --> R4["Ре-валидация Structure + HeadingValidator"]
        R4 --> P5

        P5["Проход 5 (опц.): СПИСКИ ЛИТЕРАТУРЫ • Нумерация источников • Формат ГОСТ"]
        P5 --> R5["Ре-валидация BibliographyValidator"]
    end

    R5 --> SAVE["Запаковать XML → DOCX"]
    SAVE --> RESULT(["Исправленный DOCX app/static/corrections/"])

    subgraph XML_OPS["Операции XMLDocumentEditor"]
        direction LR
        XA["Изменить <w:rPr> (шрифт, размер)"]
        XB["Изменить <w:pPr> (отступы, интервалы)"]
        XC["Изменить <w:sectPr> (поля страницы)"]
        XD["Изменить <w:numPr> (нумерация)"]
    end

    style RESULT fill:#4a4,color:#fff
```

---

## 10. API — маршруты и сервисы

```mermaid
graph TB
    subgraph ROUTES["API Маршруты (Flask Blueprints)"]
        R_AUTH["auth_routes.py /api/auth/* • register, login, logout • me, refresh • forgot/reset password • 2fa/setup, enable, disable, verify"]
        R_DOC["document_routes.py /api/document/* • upload, upload-batch • correct, generate-report • <id>/corrected"]
        R_VALID["validation_routes.py /api/validation/* • check, quick-check • validators, profiles"]
        R_PROF["profile_routes.py /api/profiles/* • GET list, GET by id • POST create • PATCH update • DELETE"]
        R_HEALTH["health_routes.py /api/health"]
        R_PREVIEW["preview_routes.py /api/preview/<id>"]
    end

    subgraph SERVICES["Сервисный слой"]
        S_VALID["ValidationEngine Оркестрирует валидаторы"]
        S_PROC["DocumentProcessor Извлечение данных DOCX"]
        S_CORR["DocumentCorrector Многопроходное исправление"]
        S_XML["XMLDocumentEditor Низкоуровневый OOXML"]
        S_WORK["WorkflowService Оркестрация end-to-end"]
        S_EMAIL["EmailService SendGrid / SMTP"]
        S_TOKEN["TokenService JWT + Redis blacklist"]
        S_TOTP["TOTPService pyotp 2FA"]
        S_VERIFY["VerificationService Email/password tokens"]
    end

    R_AUTH --> S_TOKEN & S_TOTP & S_EMAIL & S_VERIFY
    R_DOC --> S_WORK & S_PROC & S_VALID & S_CORR
    R_VALID --> S_VALID & S_PROC
    S_CORR --> S_XML
    S_WORK --> S_PROC & S_VALID & S_CORR
```

---

## 11. Диаграмма компонентов фронтенда

```mermaid
graph TB
    subgraph APP["App.tsx (корень)"]
        CTX["Контексты • AuthContext • ColorModeContext • CheckHistoryContext"]
        ROUTER["React Router v7 (lazy-loaded routes)"]
    end

    subgraph LAYOUT["Основной Layout"]
        SIDEBAR["AppSidebar app-sidebar.tsx"]
        HEADER["SiteHeader site-header.tsx"]
        NAV_MAIN["NavMain nav-main.tsx"]
        NAV_USER["NavUser nav-user.tsx"]
        NAV_DOCS["NavDocuments nav-documents.tsx"]
    end

    subgraph PAGES["Страницы (pages/)"]
        P_HOME["HomePageLinear (Landing)"]
        P_LOGIN["LoginPage (Auth)"]
        P_UPLOAD["UploadPage (Загрузка)"]
        P_CHECK["CheckPage (Результаты проверки)"]
        P_DASH["DashboardPage (Дашборд)"]
        P_REPORT["ReportPage (Отчёт)"]
        P_HIST["HistoryPage (История)"]
        P_PROF["ProfilesPage (Профили)"]
        P_KEYS["APIKeysPage (API-ключи)"]
        P_ACC["AccountPage (Аккаунт)"]
        P_ADM["AdminPage (Администратор)"]
        P_PREV["PreviewPage (Предпросмотр)"]
    end

    subgraph COMPONENTS["Компоненты (components/)"]
        C_AUTH["auth/ • AuthShell • LoginForm • RegisterForm"]
        C_UI["ui/ (Shadcn/Radix) • button, dialog, input • table, sidebar, card • badge, tooltip, tabs • (15+ компонентов)"]
        C_DOC["Документы • DocumentViewer • DataTable"]
        C_PROF["Профили • ProfileEditor • ProfileComparison • ProfileValidation • ProfileStatistics"]
        C_ERR["ErrorBoundary"]
        C_DEMO["DemoSection"]
    end

    subgraph API_CLIENT["api/client.ts"]
        AX["Axios instance + interceptors (JWT refresh)"]
        TYPES["TypeScript типы (User, Document, APIKey...)"]
    end

    APP --> LAYOUT
    APP --> PAGES
    PAGES --> COMPONENTS
    PAGES --> API_CLIENT
    LAYOUT --> C_UI
```

---

## 12. Состояния документа (State Machine)

```mermaid
stateDiagram-v2
    [*] --> UPLOADED : POST /upload (файл принят)

    UPLOADED --> CHECKING : Начало валидации (sync или Celery task)
    CHECKING --> CHECKED : ValidationEngine завершён (check_results сохранены)
    CHECKING --> ERROR : Ошибка обработки (невалидный DOCX и т.д.)

    CHECKED --> CORRECTING : POST /correct (пользователь запросил исправление)
    CHECKED --> CHECKED : Повторная проверка (другой профиль)

    CORRECTING --> CORRECTED : DocumentCorrector завершён (corrected_filename сохранён)
    CORRECTING --> ERROR : Ошибка исправления

    CORRECTED --> CORRECTING : Повторное исправление (другой профиль)

    CHECKED --> [*] : Скачать отчёт (generate-report)
    CORRECTED --> [*] : Скачать исправленный файл

    ERROR --> UPLOADED : Повторная загрузка
    ERROR --> [*] : Удалить документ

    note right of CHECKING
        WebSocket события:
        progress_update
        task_complete
        error_occurred
    end note
```

---

## 13. Аутентификация и доступ

```mermaid
flowchart TD
    subgraph REGISTER["Регистрация"]
        A1["POST /api/auth/register {email, password}"] --> B1["Валидация + хеширование пароля"]
        B1 --> C1["Создать User в DB"]
        C1 --> D1["Выдать JWT токены"]
    end

    subgraph AUTH["Логин + доступ"]
        A2["POST /api/auth/login"] --> B2["Проверить email/password"]
        B2 --> C2{"Успех?"}
        C2 -->|Нет| E2["401 Unauthorized"]
        C2 -->|Да| F2["Сгенерировать access/refresh JWT"]
        F2 --> G2["Bearer токен в защищённых маршрутах"]
        G2 --> H2{"Токен валиден?"}
        H2 -->|Нет| I2["401 Unauthorized"]
        H2 -->|Да| J2["Доступ разрешён"]
    end

    subgraph AUDIT["Аудит безопасности"]
        N["Логируются логины, ошибки аутентификации и критичные действия"]
    end

    style E2 fill:#f44,color:#fff
    style I2 fill:#f44,color:#fff
    style J2 fill:#4a4,color:#fff
```

---

## 14. Модель ролей и доступа (RBAC)

```mermaid
graph TD
    subgraph ROLES["Роли пользователей"]
        GUEST["GUEST (неаутентифицирован)"]
        USER["USER (зарегистрирован)"]
        ADMIN["ADMIN (администратор)"]
    end

    subgraph PERMS["Разрешения"]
        P1["• Проверить документ   1 раз/день"]
        P2["• Просмотр результатов • История документов"]
        P3["• Проверка 5 раз/день • Экспорт отчётов"]
        P7["• Полный доступ • Управление пользователями • Системные настройки • Метрики / мониторинг"]
    end

    GUEST --> P1
    USER --> P1 & P2 & P3
    ADMIN --> P7

    subgraph UPGRADE["Повышение роли"]
        U1["Регистрация → USER"]
        U2["Одобрение расширенного доступа → PRO"]
        U3["Подключение командного режима → TEAM"]
        U4["Корпоративное подключение → ENTERPRISE"]
        U5["Договор → ENTERPRISE"]
        U6["Ручное → ADMIN"]
    end
```

---

## 15. Диаграмма классов — Модели

```mermaid
classDiagram
    class User {
        +int id
        +str email
        +str password_hash
        +str first_name
        +str last_name
        +str organization
        +UserRole role
        +bool is_email_verified
        +str totp_secret
        +list backup_codes
        +bool totp_enabled
        +datetime created_at
        +set_password(password)
        +check_password(password) bool
        +to_dict() dict
    }

    class Document {
        +int id
        +int user_id
        +str filename
        +str file_path
        +DocumentStatus status
        +str profile_id
        +dict check_results
        +int total_issues_count
        +float completion_percentage
        +dict correction_results
        +str corrected_filename
        +str celery_task_id
        +to_dict() dict
    }

    class APIKey {
        +int id
        +int user_id
        +str name
        +str key_hash
        +str key_prefix
        +list scopes
        +int rate_limit
        +bool is_active
        +int usage_count
        +datetime last_used_at
        +datetime expires_at
        +verify_key(key) bool
        +has_scope(scope) bool
        +is_expired() bool
        +to_dict() dict
    }

    class APIKeyAudit {
        +int id
        +int user_id
        +int api_key_id
        +str event
        +dict details
        +str ip_address
        +str user_agent
        +datetime created_at
    }

    class UserRole {
        <<enumeration>>
        GUEST
        USER
        PRO
        TEAM
        ENTERPRISE
        ADMIN
    }

    class DocumentStatus {
        <<enumeration>>
        UPLOADED
        CHECKING
        CHECKED
        CORRECTING
        CORRECTED
        ERROR
    }

    User "1" --> "N" Document : uploads
    User "1" --> "N" APIKey : owns
    APIKey "1" --> "N" APIKeyAudit : logs
    User --> UserRole
    Document --> DocumentStatus
```

---

## 16. Диаграмма классов — Сервисы

```mermaid
classDiagram
    class ValidationEngine {
        +list validators
        +load_profile(profile_id) dict
        +validate_document(doc_data, profile) dict
        +aggregate_results(results) dict
        +calculate_score(issues) float
    }

    class DocumentProcessor {
        +extract_data(docx_path) dict
        +extract_paragraphs(doc) list
        +extract_tables(doc) list
        +extract_images(doc) list
        +extract_styles(doc) dict
        +extract_margins(doc) dict
        +extract_fonts(doc) list
        +extract_headers_footers(doc) dict
    }

    class DocumentCorrector {
        +correct_document_multipass(docx_path, profile) str
        +correct_fonts(doc, profile) int
        +correct_margins(doc, profile) int
        +correct_spacing(doc, profile) int
        +correct_structure(doc, profile) int
        +revalidate(doc_path, profile) dict
    }

    class XMLDocumentEditor {
        +load(docx_path)
        +edit_run_properties(xpath, props) int
        +edit_paragraph_properties(xpath, props) int
        +edit_section_properties(props) bool
        +save(output_path) str
        -_unzip(path) Path
        -_repack(xml_dir, output) str
    }

    class WorkflowService {
        +process_document(document_id, profile_id)
        +upload_and_check(file, user_id, profile_id) Document
        +check_document(document_id) dict
        +correct_document(document_id) dict
        +generate_report(document_id) str
    }

    class AuthService {
        +register(email, password, first_name) User
        +login(email, password) dict
        +refresh(refresh_token) str
        +revoke(jti) bool
    }

    class EmailService {
        +send_verification_email(user) bool
        +send_password_reset_email(user, token) bool
        +send_system_notification(user, subject) bool
        -_send_via_sendgrid(to, subject, html) bool
        -_send_via_smtp(to, subject, html) bool
    }

    class TokenService {
        +generate_tokens(user_id) dict
        +refresh_access_token(refresh_token) str
        +revoke_token(jti, expires_at)
        +is_token_revoked(jti) bool
    }

    class TOTPService {
        +generate_secret() str
        +get_qr_url(secret, email) str
        +verify_code(secret, code) bool
        +generate_backup_codes() list
        +verify_backup_code(user, code) bool
    }

    WorkflowService --> DocumentProcessor
    WorkflowService --> ValidationEngine
    WorkflowService --> DocumentCorrector
    DocumentCorrector --> XMLDocumentEditor
    ValidationEngine --> DocumentProcessor
```

---

## 17. Диаграмма классов — Валидаторы

```mermaid
classDiagram
    class BaseValidator {
        <<abstract>>
        +str name
        +str category
        +validate(doc_data, profile) ValidationResult
        +_check_rule(value, expected, tolerance) Issue
    }

    class ValidationResult {
        +str validator_name
        +list~Issue~ issues
        +bool passed
        +dict metadata
    }

    class Issue {
        +str severity "ERROR|WARNING|INFO"
        +str location "paragraph N / table M"
        +str message
        +str rule
        +str suggestion
    }

    class StructureValidator {
        +validate_sections(doc_data) list
        +validate_toc(doc_data) list
        +validate_section_order(doc_data) list
    }

    class FontValidator {
        +expected_font str
        +expected_size int
        +validate_paragraph_fonts(paragraphs) list
        +validate_heading_fonts(headings) list
        +validate_code_fonts(code_blocks) list
    }

    class MarginValidator {
        +left_cm float
        +right_cm float
        +top_cm float
        +bottom_cm float
        +validate_margins(section_props) list
    }

    class ParagraphValidator {
        +line_spacing float
        +first_line_indent_cm float
        +validate_spacing(paragraphs) list
        +validate_indent(paragraphs) list
    }

    class BibliographyValidator {
        +validate_bibliography(doc_data) list
        +validate_references(doc_data) list
        +check_source_format(source) bool
    }

    class HeadingValidator {
        +validate_hierarchy(headings) list
        +validate_numbering(headings) list
        +validate_heading_format(heading) list
    }

    class TableValidator {
        +validate_table_structure(tables) list
        +validate_captions(tables) list
        +check_caption_format(caption) bool
    }

    class CrossReferenceValidator {
        +validate_figure_refs(doc_data) list
        +validate_table_refs(doc_data) list
        +validate_section_refs(doc_data) list
    }

    BaseValidator <|-- StructureValidator
    BaseValidator <|-- FontValidator
    BaseValidator <|-- MarginValidator
    BaseValidator <|-- ParagraphValidator
    BaseValidator <|-- BibliographyValidator
    BaseValidator <|-- HeadingValidator
    BaseValidator <|-- TableValidator
    BaseValidator <|-- CrossReferenceValidator
    BaseValidator <|-- FormulaValidator
    BaseValidator <|-- ImageValidator
    BaseValidator <|-- AppendixValidator
    BaseValidator <|-- AdvancedFormatValidator
    BaseValidator <|-- HeaderFooterValidator
    BaseValidator <|-- FootnoteValidator
    BaseValidator <|-- PageBreakValidator
    BaseValidator --> ValidationResult
    ValidationResult "1" --> "N" Issue
```

---

## 18. Диаграмма классов — Корректоры

```mermaid
classDiagram
    class BaseCorrector {
        <<abstract>>
        +str name
        +apply(doc, profile) CorrectionResult
        +can_fix(issue) bool
    }

    class CorrectionResult {
        +str corrector_name
        +int fixes_applied
        +list~str~ changes_log
        +list~str~ remaining_issues
    }

    class FontCorrector {
        +target_font str
        +target_size int
        +apply(doc, profile) CorrectionResult
        +fix_paragraph_font(para, font, size)
        +fix_heading_font(heading, profile)
    }

    class FormattingCorrector {
        +apply(doc, profile) CorrectionResult
        +fix_line_spacing(para, spacing)
        +fix_first_line_indent(para, indent_cm)
        +fix_paragraph_spacing(para)
    }

    class StructureCorrector {
        +apply(doc, profile) CorrectionResult
        +fix_section_numbering(doc)
        +fix_heading_levels(doc)
        +rebuild_toc(doc)
    }

    class StyleCorrector {
        +apply(doc, profile) CorrectionResult
        +fix_margins(doc, profile)
        +fix_page_size(doc)
        +fix_orientation(doc)
    }

    class ContentCorrector {
        +apply(doc, profile) CorrectionResult
        +fix_bibliography_numbering(doc)
        +fix_figure_captions(doc)
        +fix_table_captions(doc)
    }

    class DocumentCorrector {
        +list~BaseCorrector~ correctors
        +correct_document_multipass(path, profile) str
        +_run_pass(doc, corrector, profile) CorrectionResult
        +_revalidate(path, profile) dict
    }

    class XMLDocumentEditor {
        +docx_path str
        +load()
        +save(output) str
        +edit_run_properties(para_idx, run_idx, props)
        +edit_paragraph_properties(para_idx, props)
        +edit_section_properties(props)
        -xml_tree ElementTree
    }

    BaseCorrector <|-- FontCorrector
    BaseCorrector <|-- FormattingCorrector
    BaseCorrector <|-- StructureCorrector
    BaseCorrector <|-- StyleCorrector
    BaseCorrector <|-- ContentCorrector
    DocumentCorrector "1" --> "N" BaseCorrector
    DocumentCorrector --> XMLDocumentEditor
    BaseCorrector --> CorrectionResult
```

---

## 19. Sequence: Вход пользователя

```mermaid
sequenceDiagram
    actor User as Пользователь
    participant FE as Frontend (React)
    participant AC as AuthContext
    participant API as /api/auth
    participant DB as PostgreSQL
    participant Redis as Redis

    User->>FE: Заполнить email + пароль
    User->>FE: Нажать "Войти"
    FE->>AC: login(email, password)
    AC->>API: POST /api/auth/login
    API->>DB: SELECT * FROM users WHERE email=?
    DB-->>API: User record
    API->>API: werkzeug.check_password_hash()

    alt Неверный пароль
        API-->>AC: 401 {error: "Invalid credentials"}
        AC-->>FE: throw Error
        FE-->>User: "Неверный email или пароль"
    else 2FA включён
        API-->>AC: 200 {requires_2fa: true, temp_token}
        AC-->>FE: показать форму 2FA
        User->>FE: Ввести TOTP-код
        FE->>API: POST /api/auth/2fa/verify {code, temp_token}
        API->>API: pyotp.verify(code, secret)
        API->>API: Сгенерировать JWT
        API-->>AC: 200 {access_token, refresh_token, user}
    else Успешный вход
        API->>API: Сгенерировать JWT (access 1ч + refresh 30д)
        API-->>AC: 200 {access_token, refresh_token, user}
    end

    AC->>AC: localStorage.setItem(tokens, user)
    AC-->>FE: isAuthenticated = true
    FE-->>User: Редирект → Dashboard
```

---

## 20. Sequence: Загрузка и проверка документа

```mermaid
sequenceDiagram
    actor User as Пользователь
    participant FE as Frontend
    participant BE as Backend API
    participant Celery as Celery Worker
    participant WS as WebSocket
    participant DB as PostgreSQL

    User->>FE: Перетащить DOCX файл
    User->>FE: Выбрать профиль (ГОСТ/ВУЗ)
    User->>FE: Нажать "Проверить"
    FE->>BE: POST /api/document/upload {file, profile_id} Authorization: Bearer <token>
    BE->>BE: Валидировать файл (расширение, размер ≤50MB)
    BE->>DB: INSERT INTO documents (status=UPLOADED, profile_id)
    BE->>Celery: task = process_document.delay(doc_id)
    BE->>DB: UPDATE documents SET celery_task_id=task.id
    BE-->>FE: 202 {document_id, status: "UPLOADED"}

    FE->>WS: connect()
    FE->>WS: subscribe(document_id)

    loop Обработка документа
        Celery->>WS: emit("progress_update", {doc_id, step, pct})
        WS-->>FE: progress_update event
        FE-->>User: Прогресс-бар обновляется
    end

    Celery->>DB: UPDATE documents (status=CHECKED, check_results=JSON)
    Celery->>WS: emit("task_complete", {doc_id})
    WS-->>FE: task_complete event
    FE->>BE: GET /api/validation/check?doc_id={id}
    BE->>DB: SELECT check_results
    DB-->>BE: {issues, score, completion_%}
    BE-->>FE: 200 {results}
    FE-->>User: Показать страницу результатов (CheckPage)
```

---

## 21. Sequence: Автоисправление документа

```mermaid
sequenceDiagram
    actor User as Пользователь
    participant FE as Frontend (CheckPage)
    participant BE as Backend API
    participant Corr as DocumentCorrector
    participant XML as XMLDocumentEditor
    participant DB as PostgreSQL
    participant FS as Файловая система

    User->>FE: Нажать "Автоисправить"
    FE->>BE: POST /api/document/correct {document_id}
    BE->>DB: SELECT document (status=CHECKED)
    BE->>DB: UPDATE status=CORRECTING
    BE->>Corr: correct_document_multipass(path, profile)

    loop Многопроходное исправление
        Corr->>XML: load(docx_path)
        Corr->>XML: edit_run_properties() [шрифты]
        Corr->>XML: edit_paragraph_properties() [отступы]
        Corr->>XML: edit_section_properties() [поля]
        Corr->>XML: save(temp_path)
        Corr->>Corr: revalidate(temp_path, profile)
        Corr-->>Corr: {remaining_issues}
    end

    Corr->>FS: Сохранить corrected_<id>.docx app/static/corrections/
    Corr-->>BE: {corrected_path, fixes_applied, changes_log}
    BE->>DB: UPDATE documents SET corrected_filename=... status=CORRECTED correction_results=JSON
    BE-->>FE: 200 {corrected_url, fixes_applied}
    FE-->>User: "Исправлено N ошибок!"
    FE-->>User: Кнопка "Скачать исправленный файл"

    opt Генерация отчёта
        User->>FE: Нажать "Скачать отчёт"
        FE->>BE: POST /api/document/generate-report
        BE->>BE: Сформировать DOCX-отчёт (docxtpl)
        BE->>FS: Сохранить report_<id>.docx
        BE-->>FE: {report_url}
        FE-->>User: Скачать report_<id>.docx
    end
```

---

## 22. Sequence: Refresh JWT-токена

```mermaid
sequenceDiagram
    participant FE as Frontend (axios interceptor)
    participant BE as Backend API
    participant Redis as Redis (blacklist)
    participant DB as PostgreSQL

    FE->>BE: GET /api/auth/me Authorization: Bearer <expired_access_token>
    BE->>Redis: Проверить JTI в blacklist
    BE->>BE: Декодировать JWT → TokenExpiredError
    BE-->>FE: 401 {error: "Token expired"}

    FE->>FE: Перехватчик Axios (interceptor) Обнаружить 401

    FE->>BE: POST /api/auth/refresh {refresh_token}
    BE->>BE: Декодировать refresh_token
    BE->>Redis: Проверить refresh JTI в blacklist
    alt Refresh token истёк или в blacklist
        BE-->>FE: 401 {error: "Refresh token expired"}
        FE->>FE: AuthContext.logout()
        FE-->>FE: Редирект → /login
    else OK
        BE->>DB: SELECT user WHERE id=sub
        BE->>BE: Сгенерировать новый access_token
        BE-->>FE: 200 {access_token}
        FE->>FE: Обновить localStorage.auth.token
        FE->>BE: Повторить оригинальный запрос с новым токеном
        BE-->>FE: 200 {данные}
    end
```

---

## 23. Структура профилей валидации

```mermaid
graph TB
    subgraph PROFILES["Профили (backend/profiles/)"]
        SYS1["bgpu_2023.json (БГПУ, системный)"]
        SYS2["default_gost.json (ГОСТ 7.32-2017)"]
        SYS3["gost_r_7_0_100_2018.json (ГОСТ для библиографии)"]
        CUSTOM["custom_*.json (пользовательские)"]
    end

    subgraph STRUCTURE["Структура профиля"]
        ROOT["Profile JSON"]
        ROOT --> META["Метаданные • id • name • category • is_system • version • description"]
        ROOT --> RULES["rules: {...}"]
        RULES --> FONT["font: • name: Times New Roman • size: 14 • code_size: 12"]
        RULES --> MARGINS["margins: • left: 3.0 cm • right: 1.0 cm • top: 2.0 cm • bottom: 2.0 cm"]
        RULES --> SPACING["spacing: • line_spacing: 1.5 • first_line_indent: 1.25 • before: 0 • after: 0"]
        RULES --> HEADINGS["headings: • numbering: true • bold: true • uppercase: varies"]
        RULES --> BIBLIO["bibliography: • format: GOST • numbering: true"]
        RULES --> PAGES["pages: • size: A4 • orientation: portrait • page_numbers: true"]
    end

    subgraph API_FLOW["API управления профилями"]
        GET_LIST["GET /api/profiles → все профили (system + user)"]
        GET_ONE["GET /api/profiles/<id> → один профиль"]
        POST["POST /api/profiles {name, rules} → создать пользовательский"]
        PATCH["PATCH /api/profiles/<id> {rules} → обновить (только свои)"]
        DELETE["DELETE /api/profiles/<id> → удалить (только свои)"]
    end

    SYS1 & SYS2 & SYS3 & CUSTOM --> STRUCTURE
    STRUCTURE --> API_FLOW
```

---

## 24. Дерево маршрутов фронтенда

```mermaid
graph TD
    ROOT["/"] --> HOME["HomePageLinear (Landing Page)"]

    ROOT --> AUTH["/login LoginPage (email + password)"]

    ROOT --> PROTECTED["Защищённые маршруты (требуют JWT)"]

    PROTECTED --> DASH["/dashboard DashboardPage"]
    PROTECTED --> UPLOAD["/upload UploadPage"]
    PROTECTED --> CHECK["/check/:documentId CheckPage"]
    PROTECTED --> REPORT["/report/:documentId ReportPage"]
    PROTECTED --> HISTORY["/history HistoryPage"]
    PROTECTED --> PREVIEW["/preview/:documentId PreviewPage"]

    PROTECTED --> PROFILES["/profiles ProfilesPage"]
    PROFILES --> PROF_NEW["/profiles/new ProfileEditor (create)"]
    PROFILES --> PROF_EDIT["/profiles/:id/edit ProfileEditor (edit)"]
    PROFILES --> PROF_CMP["/profiles/compare ProfileComparison"]

    PROTECTED --> ACCOUNT["/account AccountPage (профиль, 2FA, пароль)"]
    PROTECTED --> SETTINGS["/settings SettingsPage"]

    PROTECTED --> ADMIN["/admin AdminPage (только ADMIN)"]

    subgraph LAYOUTS["Layouts"]
        L_AUTH["AuthShell (форма входа)"]
        L_APP["AppLayout (sidebar + header)"]
        L_NONE["Без layout (landing, preview)"]
    end

    AUTH --> L_AUTH
    DASH & UPLOAD & CHECK --> L_APP
    HOME --> L_NONE
```

---

## 25. Обзорная диаграмма безопасности

```mermaid
graph TB
    subgraph PERIMETER["Периметр безопасности"]
        NGINX["Nginx • TLS termination • Rate limiting (IP) • Security headers"]
    end

    subgraph AUTH_LAYER["Слой аутентификации"]
        JWT["JWT Access Tokens • Expiry: 1ч • HS256 подпись • JTI в blacklist (Redis)"]
        REFRESH["JWT Refresh Tokens • Expiry: 30д • Ротация при обновлении"]
        APIKEY["API Key Auth • SHA-256 хэш в БД • Только префикс хранится • Scope-based access"]
        TOTP["2FA TOTP • RFC 6238 • 10 backup codes • Disable требует пароль"]
    end

    subgraph DATA["Защита данных"]
        PASS["Пароли • PBKDF2-SHA256 • werkzeug.security"]
        EMAIL["Email верификация • Токен в Redis (TTL 24ч) • Одноразовый"]
        RESET["Password Reset • Токен в Redis (TTL 1ч) • Одноразовый"]
    end

    subgraph RATE["Rate Limiting"]
        RL_GLOBAL["Глобальный: 100 req/мин"]
        RL_LOGIN["Login: 20 попыток/ч"]
        RL_UPLOAD["Upload: 10 файлов/ч (базовый план)"]
        RL_API["API Keys: индивидуальный"]
    end

    subgraph VALIDATION["Валидация входных данных"]
        FV["Файлы: только .docx, ≤50MB"]
        EV["Email: email-validator"]
        PV["Пароли: мин 8 символов"]
        TV["Токены: JWT + signature verify"]
    end

    subgraph DB_SEC["Безопасность БД"]
        ORM["SQLAlchemy ORM (параметрические запросы)"]
        NO_SQL["Нет сырых SQL-запросов"]
        ENUM["Enum типы для ролей и статусов"]
    end

    NGINX --> JWT & APIKEY
    JWT --> AUTH_LAYER
    TOTP --> AUTH_LAYER
    AUTH_LAYER --> RATE
    RATE --> VALIDATION
    VALIDATION --> DB_SEC
    DATA --> AUTH_LAYER
```
