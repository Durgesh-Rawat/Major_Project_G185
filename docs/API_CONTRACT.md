# API Contract

The contract is **driven by the existing frontend** (`frontend/types/*.ts`, `frontend/constants/endpoints.ts`,
`frontend/services/*.ts`). Where the original project brief and the frontend differed, the frontend won; every deviation
is listed in [Agreed deviations from the brief](#agreed-deviations-from-the-brief). The reference half of this file is
generated from the code (`python -m scripts.generate_docs`), and `/docs` (Swagger UI) is available in development.

## Conventions

| Topic | Rule |
|---|---|
| Base URL | `http://localhost:8000` (`NEXT_PUBLIC_API_URL`) |
| JSON casing | **camelCase** in requests and responses (Pydantic aliases) |
| IDs | strings on the wire (integers in PostgreSQL) |
| Dates | ISO-8601 strings; job `deadline` is `YYYY-MM-DD` |
| Pagination | `?page=1&pageSize=10` (max 100) → `{ "items": [...], "total": 0, "page": 1, "pageSize": 10 }` |
| Errors | `{"detail": "message"}` (+ optional `"code"`), validation errors `{"detail":[{"loc":[...],"msg":"..."}]}` with HTTP 422; no internal details are ever returned |
| Status codes | 200/201/202/204 success · 400 bad input · 401 not signed in · 403 wrong role/origin · 404 not found **or not yours** · 409 conflict · 413 file too large · 422 validation · 429 rate limited |

Machine-readable `code` values: `RESUME_REQUIRED`, `ALREADY_APPLIED`, `JOB_CLOSED`, `COMPANY_REQUIRED`.

## Authentication

* **httpOnly cookie session** (`NEXT_PUBLIC_AUTH_STRATEGY=cookie`). `POST /api/auth/login` and `/register` respond with
  `{ "user": {...} }` and `Set-Cookie: rs_session=<JWT>; HttpOnly; SameSite=Lax; Path=/` (`Secure` when `COOKIE_SECURE=true`).
  The token is never exposed to JavaScript. Expiry: `ACCESS_TOKEN_EXPIRE_MINUTES` (default 12 h).
* The frontend sends `withCredentials: true`; the backend allows **explicit origins only** (`CORS_ORIGINS`) with credentials.
* **CSRF defence:** `SameSite=Lax` plus an `Origin` check — any `POST/PUT/PATCH/DELETE` carrying an `Origin` that is not in
  `CORS_ORIGINS` is rejected with 403.
* `401` → the frontend redirects to `/login?reason=expired`. Deactivated users get `403` at login and `401` on existing sessions.
* Logout clears the cookie (stateless JWT: a copied token stays valid until it expires — see limitations in the backend README).
* Admins cannot register publicly (`role` accepts only `CANDIDATE` or `RECRUITER`); create one with `python -m scripts.create_admin`.

## Application statuses

`APPLIED` → `UNDER_REVIEW` → `SHORTLISTED` → `INTERVIEW` → `SELECTED`, or `REJECTED` at any point. The recruiter may set any
status (`PATCH /api/applications/{id}/status`); every change is recorded in the candidate-visible `history` and notifies the
candidate (`SHORTLISTED` / `INTERVIEW` notifications use their own type).

## Resume parsing status

`Resume.parseStatus`: `UPLOADED` (stored) → `PARSING` → `PARSED` (the AI engine read it) or `FAILED` (corrupt, password-protected,
scanned image without text, …). Applicants carry `resumeStatus` = `MISSING | UPLOADED | PARSING | PARSED | FAILED`.
One active resume per candidate; uploading a new one replaces the old file and re-points the candidate's existing applications to it.

## Screening

* `POST /api/screening/{jobId}/analyze` queues a background run for applicants **without a completed result** (failed ones are
  retried); `?rescreen=true` re-analyses everyone. Returns `202` with the run state, or `200` if a run is already in progress /
  nothing is left to do. Only one `QUEUED`/`RUNNING` run per job is possible (database-enforced).
* Run state `AnalyzeResponse.status`: `QUEUED → RUNNING → COMPLETED | FAILED` (`FAILED` = none of the resumes could be analysed).
  Poll `GET /api/screening/{jobId}/status` (`total`, `processed`, `failed`). The frontend does this every 1.5 s.
* Per applicant: `Applicant.screeningStatus` = `NOT_SCREENED | PENDING | COMPLETED | FAILED`; the reason for a failure is stored
  in `screening_results.error_message`.
* `ScreeningResult` fields (all scores 0–100 or **`null` when that component could not be assessed**):

| field | meaning |
|---|---|
| `overallScore` | weighted mean of the available components (weights renormalised) — default skills 40 %, experience 25 %, education 10 %, semantic 25 % |
| `skillsScore` | required-skill coverage (80 %) + preferred-skill coverage (20 %) |
| `experienceScore` | dated experience vs. the job's requirement, blended with evidence of required skills in experience/projects |
| `educationScore` | highest degree level (and field) vs. the job's requirement; `null` if the job states none |
| `semanticScore` | calibrated cosine similarity between resume content and the job text |
| `matchingSkills` / `missingSkills` | **required** skills found / not found |
| `preferredSkillsMatched` | preferred skills found |
| `strengths` / `verificationAreas` | rule-generated, evidence-based statements |
| `extractionWarnings` | extraction limits and fallbacks (e.g. keyword similarity used because the embedding model was unavailable) |
| `embeddingBackend`, `weightsUsed` | transparency: which similarity backend and weights produced the score |

The score is a decision-support signal; it never changes an application's status.

## Agreed deviations from the brief

| Brief | Implemented (frontend contract) |
|---|---|
| `DELETE /candidates/resume/{id}` | `GET/DELETE /api/candidates/resume` (single resume) + `/resume/download` |
| `GET /recruiter/profile` | `GET/PUT /api/recruiter/company` (+ `/company/logo`) |
| `GET /recruiter/applicants/{candidateId}` | `GET /api/recruiter/applications/{applicationId}`; the brief's path also exists and returns that candidate's latest application to one of your jobs |
| `PATCH /notifications/…/read` | `POST` (used by the frontend); `PATCH` is also accepted |
| `/screening/{job}/results/{candidateId}` | implemented, plus `/screening/{job}/status` for polling |
| snake_case fields (`skill_match_score`) | camelCase UI names (`skillsScore`, `semanticScore`, `verificationAreas`, `summary`); extra fields are additive |
| `GET /jobs/{id}/applicants` | `GET /api/recruiter/jobs/{jobId}/applicants` |
| — | extras the UI needs: candidate dashboard, avatar upload, bookmarks, `PATCH /jobs/{id}/active`, `POST /jobs/{id}/report`, forgot/reset password, `/api/contact`, admin user status / job moderation / analytics, `/api/health`, `/api/health/ai` |

## Reference (generated)

<!-- BEGIN GENERATED -->

<!-- GENERATED by `python -m scripts.generate_docs` from the FastAPI OpenAPI spec. Do not edit this half by hand. -->

### admin

#### `GET /api/admin/analytics`

Access: **ADMIN**

Response **200** — 
`AdminAnalyticsOut`

| field | type | required |
|---|---|---|
| `registrations` | `RegistrationPoint[]` | yes |
| `jobPostings` | `TimePointOut[]` | yes |
| `applicationStats` | `StatusCount[]` | yes |
| `screeningActivity` | `TimePointOut[]` | yes |

#### `GET /api/admin/dashboard`

Access: **ADMIN**

Response **200** — 
`AdminDashboardOut`

| field | type | required |
|---|---|---|
| `totals` | `AdminTotals` | yes |
| `activity` | `AdminActivityPoint[]` | yes |

#### `GET /api/admin/jobs`

Access: **ADMIN**

Parameters: `q`, `isActive`, `employmentType`, `flaggedOnly`, `sort`, `page`, `pageSize`

Response **200** — 
`Paginated_JobOut_`

| field | type | required |
|---|---|---|
| `items` | `JobOut[]` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `pageSize` | `integer` | yes |

#### `DELETE /api/admin/jobs/{job_id}`

Access: **ADMIN**

Parameters: `job_id` (path)

Response **204**

#### `POST /api/admin/jobs/{job_id}/moderation`

Access: **ADMIN**

Parameters: `job_id` (path)

Request body — 
`ModerationIn`

| field | type | required |
|---|---|---|
| `action` | `string` | yes |

Response **204**

#### `GET /api/admin/users`

Access: **ADMIN**

Parameters: `q`, `role`, `isActive`, `page`, `pageSize`

Response **200** — 
`Paginated_AdminUserOut_`

| field | type | required |
|---|---|---|
| `items` | `AdminUserOut[]` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `pageSize` | `integer` | yes |

#### `PATCH /api/admin/users/{user_id}/status`

Access: **ADMIN**

Parameters: `user_id` (path)

Request body — 
`AdminStatusIn`

| field | type | required |
|---|---|---|
| `isActive` | `boolean` | yes |

Response **200** — 
`AdminUserOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `name` | `string` | yes |
| `email` | `string` | yes |
| `role` | `"CANDIDATE" | "RECRUITER" | "ADMIN"` | yes |
| `isActive` | `boolean` | yes |
| `createdAt` | `string` | yes |
| `lastActiveAt` | `null | string` | no |

### applications

#### `GET /api/applications`

Access: **CANDIDATE**

Response **200** — 
_array of_ `ApplicationOut`
`ApplicationOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `jobId` | `string` | yes |
| `jobTitle` | `string` | yes |
| `companyName` | `string` | yes |
| `location` | `string` | yes |
| `appliedAt` | `string` | yes |
| `status` | `"APPLIED" | "UNDER_REVIEW" | "SHORTLISTED" | "INTERVIEW" | "SELECTED" | "REJECTED"` | yes |
| `history` | `ApplicationEventOut[]` | yes |

#### `POST /api/applications`

Access: **CANDIDATE**

Request body — 
`ApplyIn`

| field | type | required |
|---|---|---|
| `jobId` | `string` | yes |

Response **201** — 
`ApplicationOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `jobId` | `string` | yes |
| `jobTitle` | `string` | yes |
| `companyName` | `string` | yes |
| `location` | `string` | yes |
| `appliedAt` | `string` | yes |
| `status` | `"APPLIED" | "UNDER_REVIEW" | "SHORTLISTED" | "INTERVIEW" | "SELECTED" | "REJECTED"` | yes |
| `history` | `ApplicationEventOut[]` | yes |

#### `GET /api/applications/{application_id}`

Access: **CANDIDATE**

Parameters: `application_id` (path)

Response **200** — 
`ApplicationOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `jobId` | `string` | yes |
| `jobTitle` | `string` | yes |
| `companyName` | `string` | yes |
| `location` | `string` | yes |
| `appliedAt` | `string` | yes |
| `status` | `"APPLIED" | "UNDER_REVIEW" | "SHORTLISTED" | "INTERVIEW" | "SELECTED" | "REJECTED"` | yes |
| `history` | `ApplicationEventOut[]` | yes |

#### `PATCH /api/applications/{application_id}/status`

Access: **RECRUITER**

Parameters: `application_id` (path)

Request body — 
`StatusUpdateIn`

| field | type | required |
|---|---|---|
| `status` | `"APPLIED" | "UNDER_REVIEW" | "SHORTLISTED" | "INTERVIEW" | "SELECTED" | "REJECTED"` | yes |
| `note` | `null | string` | no |

Response **200** — 
`ApplicantOut`

| field | type | required |
|---|---|---|
| `applicationId` | `string` | yes |
| `jobId` | `string` | yes |
| `jobTitle` | `string` | yes |
| `candidateId` | `string` | yes |
| `candidateName` | `string` | yes |
| `email` | `null | string` | no |
| `avatarUrl` | `null | string` | no |
| `appliedAt` | `string` | yes |
| `resumeStatus` | `"MISSING" | "UPLOADED" | "PARSING" | "PARSED" | "FAILED"` | yes |
| `screeningStatus` | `"NOT_SCREENED" | "PENDING" | "COMPLETED" | "FAILED"` | yes |
| `aiScore` | `null | number` | no |
| `status` | `"APPLIED" | "UNDER_REVIEW" | "SHORTLISTED" | "INTERVIEW" | "SELECTED" | "REJECTED"` | yes |

### auth

#### `POST /api/auth/forgot-password`

Access: **public**

Request body — 
`ForgotPasswordIn`

| field | type | required |
|---|---|---|
| `email` | `string` | yes |

Response **200** — 
`Message`

| field | type | required |
|---|---|---|
| `detail` | `string` | yes |

#### `POST /api/auth/login`

Access: **public**

Request body — 
`LoginIn`

| field | type | required |
|---|---|---|
| `email` | `string` | yes |
| `password` | `string` | yes |

Response **200** — 
`AuthResponse`

| field | type | required |
|---|---|---|
| `user` | `UserOut` | yes |

#### `POST /api/auth/logout`

Access: **public**

Response **204**

#### `GET /api/auth/me`

Access: **public**

Response **200** — 
`UserOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `name` | `string` | yes |
| `email` | `string` | yes |
| `role` | `"CANDIDATE" | "RECRUITER" | "ADMIN"` | yes |
| `avatarUrl` | `null | string` | no |
| `isActive` | `boolean` | yes |
| `createdAt` | `string` | yes |

#### `POST /api/auth/register`

Access: **public**

Request body — 
`RegisterIn`

| field | type | required |
|---|---|---|
| `name` | `string` | yes |
| `email` | `string` | yes |
| `password` | `string` | yes |
| `role` | `"CANDIDATE" | "RECRUITER"` | yes |
| `companyName` | `null | string` | no |

Response **201** — 
`AuthResponse`

| field | type | required |
|---|---|---|
| `user` | `UserOut` | yes |

#### `POST /api/auth/reset-password`

Access: **public**

Request body — 
`ResetPasswordIn`

| field | type | required |
|---|---|---|
| `token` | `string` | yes |
| `password` | `string` | yes |

Response **200** — 
`Message`

| field | type | required |
|---|---|---|
| `detail` | `string` | yes |

### candidates

#### `GET /api/candidates/applications`

Access: **CANDIDATE**

Response **200** — 
_array of_ `ApplicationOut`
`ApplicationOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `jobId` | `string` | yes |
| `jobTitle` | `string` | yes |
| `companyName` | `string` | yes |
| `location` | `string` | yes |
| `appliedAt` | `string` | yes |
| `status` | `"APPLIED" | "UNDER_REVIEW" | "SHORTLISTED" | "INTERVIEW" | "SELECTED" | "REJECTED"` | yes |
| `history` | `ApplicationEventOut[]` | yes |

#### `GET /api/candidates/bookmarks`

Access: **CANDIDATE**

Response **200** — 
_array of_ `JobOut`
`JobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |

#### `POST /api/candidates/bookmarks`

Access: **CANDIDATE**

Request body — 
`BookmarkIn`

| field | type | required |
|---|---|---|
| `jobId` | `string` | yes |

Response **201** — 
`JobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |

#### `DELETE /api/candidates/bookmarks/{job_id}`

Access: **CANDIDATE**

Parameters: `job_id` (path)

Response **204**

#### `GET /api/candidates/dashboard`

Access: **CANDIDATE**

Response **200** — 
`CandidateDashboardOut`

| field | type | required |
|---|---|---|
| `profileCompletion` | `integer` | yes |
| `resume` | `ResumeOut | null` | no |
| `totals` | `CandidateTotals` | yes |
| `recommendedJobs` | `RecommendedJobOut[]` | yes |
| `recentActivity` | `ApplicationOut[]` | yes |

#### `GET /api/candidates/profile`

Access: **CANDIDATE**

Response **200** — 
`CandidateProfileOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `fullName` | `string` | yes |
| `email` | `string` | yes |
| `phone` | `null | string` | no |
| `location` | `null | string` | no |
| `avatarUrl` | `null | string` | no |
| `headline` | `null | string` | no |
| `summary` | `null | string` | no |
| `college` | `null | string` | no |
| `degree` | `null | string` | no |
| `graduationYear` | `integer | null` | no |
| `education` | `EducationIn[]` | no |
| `skills` | `string[]` | no |
| `experience` | `WorkExperienceIn[]` | no |
| `projects` | `ProjectIn[]` | no |
| `certifications` | `CertificationIn[]` | no |
| `linkedinUrl` | `null | string` | no |
| `githubUrl` | `null | string` | no |
| `portfolioUrl` | `null | string` | no |

#### `PUT /api/candidates/profile`

Access: **CANDIDATE**

Request body — 
`CandidateProfileUpdate`

| field | type | required |
|---|---|---|
| `fullName` | `null | string` | no |
| `phone` | `null | string` | no |
| `location` | `null | string` | no |
| `headline` | `null | string` | no |
| `summary` | `null | string` | no |
| `college` | `null | string` | no |
| `degree` | `null | string` | no |
| `graduationYear` | `integer | null` | no |
| `education` | `EducationIn[] | null` | no |
| `skills` | `null | string[]` | no |
| `experience` | `WorkExperienceIn[] | null` | no |
| `projects` | `ProjectIn[] | null` | no |
| `certifications` | `CertificationIn[] | null` | no |
| `linkedinUrl` | `null | string` | no |
| `githubUrl` | `null | string` | no |
| `portfolioUrl` | `null | string` | no |
| `id` | `null | string` | no |
| `email` | `null | string` | no |
| `avatarUrl` | `null | string` | no |

Response **200** — 
`CandidateProfileOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `fullName` | `string` | yes |
| `email` | `string` | yes |
| `phone` | `null | string` | no |
| `location` | `null | string` | no |
| `avatarUrl` | `null | string` | no |
| `headline` | `null | string` | no |
| `summary` | `null | string` | no |
| `college` | `null | string` | no |
| `degree` | `null | string` | no |
| `graduationYear` | `integer | null` | no |
| `education` | `EducationIn[]` | no |
| `skills` | `string[]` | no |
| `experience` | `WorkExperienceIn[]` | no |
| `projects` | `ProjectIn[]` | no |
| `certifications` | `CertificationIn[]` | no |
| `linkedinUrl` | `null | string` | no |
| `githubUrl` | `null | string` | no |
| `portfolioUrl` | `null | string` | no |

#### `POST /api/candidates/profile/avatar`

Access: **CANDIDATE**

Request body — `multipart/form-data` with a `file` part

Response **200** — 
`UrlOut`

| field | type | required |
|---|---|---|
| `url` | `string` | yes |

#### `GET /api/candidates/recommended-jobs`

Access: **CANDIDATE**

Parameters: `limit`

Response **200** — 
_array of_ `RecommendedJobOut`
`RecommendedJobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |
| `matchScore` | `null | number` | no |
| `matchExplanation` | `null | string` | no |
| `matchingSkills` | `string[]` | no |
| `missingSkills` | `string[]` | no |

#### `GET /api/candidates/resume`

Access: **CANDIDATE**

Response **200** — 
`ResumeOut | null`

#### `DELETE /api/candidates/resume`

Access: **CANDIDATE**

Response **204**

#### `GET /api/candidates/resume/download`

Access: **CANDIDATE**

Response **200** — 
`any`

#### `POST /api/candidates/resume/upload`

Access: **CANDIDATE**

Request body — `multipart/form-data` with a `file` part

Response **201** — 
`ResumeOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `fileName` | `string` | yes |
| `fileSize` | `integer` | yes |
| `mimeType` | `string` | yes |
| `uploadedAt` | `string` | yes |
| `downloadUrl` | `null | string` | no |
| `parseStatus` | `"UPLOADED" | "PARSING" | "PARSED" | "FAILED"` | yes |

### public

#### `POST /api/contact`

Access: **public**

Request body — 
`ContactIn`

| field | type | required |
|---|---|---|
| `name` | `string` | yes |
| `email` | `string` | yes |
| `subject` | `string` | yes |
| `message` | `string` | yes |

Response **201** — 
`Message`

| field | type | required |
|---|---|---|
| `detail` | `string` | yes |

### health

#### `GET /api/health`

Access: **public**

Response **200** — 
`any`

#### `GET /api/health/ai`

Access: **public**

Response **200** — 
`any`

### jobs

#### `GET /api/jobs`

Access: **public**

Parameters: `q`, `location`, `employmentType`, `experienceLevel`, `skills`, `sort`, `companyId`, `page`, `pageSize`

Response **200** — 
`Paginated_JobOut_`

| field | type | required |
|---|---|---|
| `items` | `JobOut[]` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `pageSize` | `integer` | yes |

#### `POST /api/jobs`

Access: **RECRUITER (owner)**

Request body — 
`JobFormIn`

| field | type | required |
|---|---|---|
| `title` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | no |
| `preferredSkills` | `string[]` | no |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | no |
| `educationRequirements` | `string` | no |
| `location` | `string` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `openings` | `integer` | no |
| `deadline` | `string` | yes |

Response **201** — 
`JobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |

#### `GET /api/jobs/{job_id}`

Access: **public**

Parameters: `job_id` (path)

Response **200** — 
`JobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |

#### `PUT /api/jobs/{job_id}`

Access: **RECRUITER (owner)**

Parameters: `job_id` (path)

Request body — 
`JobFormIn`

| field | type | required |
|---|---|---|
| `title` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | no |
| `preferredSkills` | `string[]` | no |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | no |
| `educationRequirements` | `string` | no |
| `location` | `string` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `openings` | `integer` | no |
| `deadline` | `string` | yes |

Response **200** — 
`JobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |

#### `DELETE /api/jobs/{job_id}`

Access: **RECRUITER (owner)**

Parameters: `job_id` (path)

Response **204**

#### `PATCH /api/jobs/{job_id}/active`

Access: **RECRUITER (owner)**

Parameters: `job_id` (path)

Request body — 
`JobActiveIn`

| field | type | required |
|---|---|---|
| `isActive` | `boolean` | yes |

Response **200** — 
`JobOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `title` | `string` | yes |
| `companyId` | `string` | yes |
| `companyName` | `string` | yes |
| `companyLogoUrl` | `null | string` | no |
| `location` | `string` | yes |
| `employmentType` | `"FULL_TIME" | "PART_TIME" | "INTERNSHIP" | "CONTRACT" | "REMOTE"` | yes |
| `experienceLevel` | `"FRESHER" | "JUNIOR" | "MID" | "SENIOR"` | yes |
| `experienceRequired` | `string` | yes |
| `educationRequirements` | `string` | yes |
| `description` | `string` | yes |
| `requiredSkills` | `string[]` | yes |
| `preferredSkills` | `string[]` | yes |
| `salaryMin` | `integer | null` | no |
| `salaryMax` | `integer | null` | no |
| `openings` | `integer` | yes |
| `deadline` | `string` | yes |
| `postedAt` | `string` | yes |
| `isActive` | `boolean` | yes |
| `applicantsCount` | `integer | null` | no |
| `isFlagged` | `boolean | null` | no |
| `flagReason` | `null | string` | no |

#### `POST /api/jobs/{job_id}/report`

Access: **CANDIDATE**

Parameters: `job_id` (path)

Request body — 
`ReportIn`

| field | type | required |
|---|---|---|
| `reason` | `string` | yes |

Response **204**

### notifications

#### `GET /api/notifications`

Access: **any signed-in user**

Parameters: `limit`

Response **200** — 
_array of_ `NotificationOut`
`NotificationOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `type` | `"APPLICATION_UPDATE" | "SHORTLISTED" | "INTERVIEW" | "NEW_APPLICANT" | "SCREENING_COMPLETE" | "SYSTEM"` | yes |
| `title` | `string` | yes |
| `message` | `string` | yes |
| `createdAt` | `string` | yes |
| `isRead` | `boolean` | yes |
| `href` | `null | string` | no |

#### `POST /api/notifications/read-all`

Access: **any signed-in user**

Response **204**

#### `PATCH /api/notifications/read-all`

Access: **any signed-in user**

Response **204**

#### `POST /api/notifications/{notification_id}/read`

Access: **any signed-in user**

Parameters: `notification_id` (path)

Response **204**

#### `PATCH /api/notifications/{notification_id}/read`

Access: **any signed-in user**

Parameters: `notification_id` (path)

Response **204**

### recruiter

#### `GET /api/recruiter/applicants`

Access: **RECRUITER**

Parameters: `q`, `jobId`, `status`, `screeningStatus`, `minScore`, `maxScore`, `sort`, `page`, `pageSize`

Response **200** — 
`Paginated_ApplicantOut_`

| field | type | required |
|---|---|---|
| `items` | `ApplicantOut[]` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `pageSize` | `integer` | yes |

#### `GET /api/recruiter/applicants/{candidate_id}`

Access: **RECRUITER**

Parameters: `candidate_id` (path)

Response **200** — 
`any`

#### `GET /api/recruiter/applications/{application_id}`

Access: **RECRUITER**

Parameters: `application_id` (path)

Response **200** — 
`CandidateDetailsOut`

| field | type | required |
|---|---|---|
| `applicant` | `ApplicantOut` | yes |
| `profile` | `CandidateProfileOut` | yes |
| `resume` | `ResumeOut | null` | no |
| `screening` | `ScreeningResultOut | null` | no |

#### `GET /api/recruiter/applications/{application_id}/resume`

Access: **RECRUITER**

Parameters: `application_id` (path)

Response **200** — 
`any`

#### `GET /api/recruiter/candidates/{candidate_id}/resume`

Access: **RECRUITER**

Parameters: `candidate_id` (path)

Response **200** — 
`any`

#### `GET /api/recruiter/company`

Access: **RECRUITER**

Response **200** — 
`CompanyOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `name` | `string` | yes |
| `logoUrl` | `null | string` | no |
| `description` | `string` | yes |
| `website` | `null | string` | no |
| `location` | `null | string` | no |
| `industry` | `null | string` | no |
| `size` | `null | string` | no |

#### `PUT /api/recruiter/company`

Access: **RECRUITER**

Request body — 
`CompanyUpdate`

| field | type | required |
|---|---|---|
| `name` | `null | string` | no |
| `description` | `null | string` | no |
| `website` | `null | string` | no |
| `location` | `null | string` | no |
| `industry` | `null | string` | no |
| `size` | `null | string` | no |
| `id` | `null | string` | no |
| `logoUrl` | `null | string` | no |

Response **200** — 
`CompanyOut`

| field | type | required |
|---|---|---|
| `id` | `string` | yes |
| `name` | `string` | yes |
| `logoUrl` | `null | string` | no |
| `description` | `string` | yes |
| `website` | `null | string` | no |
| `location` | `null | string` | no |
| `industry` | `null | string` | no |
| `size` | `null | string` | no |

#### `POST /api/recruiter/company/logo`

Access: **RECRUITER**

Request body — `multipart/form-data` with a `file` part

Response **200** — 
`UrlOut`

| field | type | required |
|---|---|---|
| `url` | `string` | yes |

#### `GET /api/recruiter/dashboard`

Access: **RECRUITER**

Response **200** — 
`RecruiterDashboardOut`

| field | type | required |
|---|---|---|
| `totals` | `RecruiterTotals` | yes |
| `recentApplications` | `ApplicantOut[]` | yes |
| `jobPerformance` | `JobPerformanceOut[]` | yes |
| `applicationsTrend` | `TimePointOut[]` | yes |
| `screeningActivity` | `ScreeningActivityOut` | yes |

#### `GET /api/recruiter/jobs`

Access: **RECRUITER**

Parameters: `q`, `isActive`, `employmentType`, `sort`, `page`, `pageSize`

Response **200** — 
`Paginated_JobOut_`

| field | type | required |
|---|---|---|
| `items` | `JobOut[]` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `pageSize` | `integer` | yes |

#### `GET /api/recruiter/jobs/{job_id}/applicants`

Access: **RECRUITER**

Parameters: `job_id` (path), `q`, `status`, `screeningStatus`, `minScore`, `maxScore`, `sort`, `page`, `pageSize`

Response **200** — 
`Paginated_ApplicantOut_`

| field | type | required |
|---|---|---|
| `items` | `ApplicantOut[]` | yes |
| `total` | `integer` | yes |
| `page` | `integer` | yes |
| `pageSize` | `integer` | yes |

### screening

#### `POST /api/screening/{job_id}/analyze`

Access: **RECRUITER**

Parameters: `job_id` (path), `rescreen`

Response **202** — 
`AnalyzeOut`

| field | type | required |
|---|---|---|
| `jobId` | `string` | yes |
| `runId` | `null | string` | no |
| `status` | `"QUEUED" | "RUNNING" | "COMPLETED" | "FAILED"` | yes |
| `analyzed` | `integer | null` | no |
| `total` | `integer | null` | no |
| `processed` | `integer | null` | no |
| `failed` | `integer | null` | no |
| `message` | `null | string` | no |

#### `GET /api/screening/{job_id}/results`

Access: **RECRUITER**

Parameters: `job_id` (path), `minScore`, `maxScore`, `sort`

Response **200** — 
_array of_ `ScreeningResultOut`
`ScreeningResultOut`

| field | type | required |
|---|---|---|
| `applicationId` | `string` | yes |
| `candidateId` | `string` | yes |
| `candidateName` | `string` | yes |
| `jobId` | `string` | yes |
| `overallScore` | `number` | yes |
| `skillsScore` | `null | number` | no |
| `experienceScore` | `null | number` | no |
| `educationScore` | `null | number` | no |
| `semanticScore` | `null | number` | no |
| `matchingSkills` | `string[]` | yes |
| `missingSkills` | `string[]` | yes |
| `preferredSkillsMatched` | `string[]` | no |
| `strengths` | `string[]` | yes |
| `verificationAreas` | `string[]` | yes |
| `extractionWarnings` | `string[]` | no |
| `summary` | `null | string` | no |
| `embeddingBackend` | `null | string` | no |
| `weightsUsed` | `null | object` | no |
| `generatedAt` | `string` | yes |

#### `GET /api/screening/{job_id}/results/{candidate_id}`

Access: **RECRUITER**

Parameters: `job_id` (path), `candidate_id` (path)

Response **200** — 
`ScreeningResultOut`

| field | type | required |
|---|---|---|
| `applicationId` | `string` | yes |
| `candidateId` | `string` | yes |
| `candidateName` | `string` | yes |
| `jobId` | `string` | yes |
| `overallScore` | `number` | yes |
| `skillsScore` | `null | number` | no |
| `experienceScore` | `null | number` | no |
| `educationScore` | `null | number` | no |
| `semanticScore` | `null | number` | no |
| `matchingSkills` | `string[]` | yes |
| `missingSkills` | `string[]` | yes |
| `preferredSkillsMatched` | `string[]` | no |
| `strengths` | `string[]` | yes |
| `verificationAreas` | `string[]` | yes |
| `extractionWarnings` | `string[]` | no |
| `summary` | `null | string` | no |
| `embeddingBackend` | `null | string` | no |
| `weightsUsed` | `null | object` | no |
| `generatedAt` | `string` | yes |

#### `GET /api/screening/{job_id}/status`

Access: **RECRUITER**

Parameters: `job_id` (path)

Response **200** — 
`AnalyzeOut`

| field | type | required |
|---|---|---|
| `jobId` | `string` | yes |
| `runId` | `null | string` | no |
| `status` | `"QUEUED" | "RUNNING" | "COMPLETED" | "FAILED"` | yes |
| `analyzed` | `integer | null` | no |
| `total` | `integer | null` | no |
| `processed` | `integer | null` | no |
| `failed` | `integer | null` | no |
| `message` | `null | string` | no |

