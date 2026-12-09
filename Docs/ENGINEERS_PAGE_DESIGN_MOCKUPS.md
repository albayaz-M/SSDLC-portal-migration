# Engineers/Users Metrics Page - Design Mockups & UX Flows

**Document Version:** 1.0  
**Date:** March 18, 2026  
**Purpose:** Visual design reference and user flow documentation

---

## 1. Page Layout Mockups

### 1.1 Engineers List View (Main Dashboard)

```
╔═══════════════════════════════════════════════════════════════════════╗
║                        SSDLC Portal Logo                             ║
║  Home > Engineers Performance Dashboard                              ║
╚═══════════════════════════════════════════════════════════════════════╝

┌───────────────────────────────────────────────────────────────────────┐
│ 👨‍💼 Engineers Performance Dashboard                  [Last updated: 2m] │
│ View detailed metrics for individual security reviewers              │
└───────────────────────────────────────────────────────────────────────┘

╔═════════════════════ FILTER BAR (STICKY) ═══════════════════════════╗
║                                                                      ║
║  📅 Date Range: [Last 7 Days ▼]  👤 Engineer: [All ▼]              ║
║  🏢 Team: [All ▼]  📊 Status: [Select ▼]  [🔄 Refresh] [⬇️ Export] ║
║                                                                      ║
║  [Clear All Filters]                                                 ║
╚══════════════════════════════════════════════════════════════════════╝

┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ 📊 Total Assigned     ┃ ✅ Total Closed        ┃ ⏳ Pending (Active) ┃
┃ ─────────────────────  ┃ ──────────────────────  ┃ ──────────────────  ┃
┃        24             ┃           18           ┃         6           ┃
┃ All reviews ever      ┃ Approved/Declined      ┃ Open/In Progress    ┃
┃ assigned             ┃ and closed reviews     ┃ reviews             ┃
┗━━━━━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━━━━┛

┏━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┓
┃ ⬆️ Max Time   ┃ ⬇️ Min Time   ┃ ➡️ Avg Time   ┃ 📈 Total Time ┃
┃ ─────────────  ┃ ─────────────  ┃ ─────────────  ┃ ─────────────  ┃
┃ 48.5 hrs      ┃ 2.5 hrs       ┃ 12.3 hrs      ┃ 221.4 hrs     ┃
┃ From ADO data ┃ From ADO data ┃ From ADO data ┃ Completed only┃
┗━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━┛

┏━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━┓
┃ Open   ┃ Started┃ In Prog┃Approved┃Declined/Other┃
┃ ─────  ┃ ─────  ┃ ────── ┃────────┃──────────────┃
┃  2 (8%)┃ 1 (4%)┃ 3 (12%)┃10 (42%)┃ 8 (34%)      ┃
┗━━━━━━━━┻━━━━━━━━┻━━━━━━━━┻━━━━━━━━┻━━━━━━━━━━━━━━┛

╔═══════════════════════════════════════════════════════════════════════╗
║ ENGINEERS PERFORMANCE TABLE                                          ║
╠═════════════════════╦═════════╦═════════╦═════════╦═════════════════╣
║ Engineer Name       ║ Open    ║ Started ║ In Prog ║ Total Assigned  ║
╠═════════════════════╬═════════╬═════════╬═════════╬═════════════════╣
║ John Smith          ║   2     ║    1    ║    3    ║       8         ║
║ john.smith@co...    ║ 🔵 Open ║ 🟣 St..║ 🟠 In..║ Team: AppSec   ║
║ [View Details] [👤] ║         ║         ║         ║ Avg Time: 12.3 ║
╠═════════════════════╬═════════╬═════════╬═════════╬═════════════════╣
║ Jane Doe            ║   1     ║    2    ║    0    ║       5         ║
║ jane.doe@co...      ║ 🔵 Open ║ 🟣 St..║ ─────   ║ Team: Network  ║
║ [View Details] [👤] ║         ║         ║         ║ Avg Time: 8.5  ║
╠═════════════════════╬═════════╬═════════╬═════════╬═════════════════╣
║ Bob Johnson         ║   0     ║    0    ║    0    ║       3         ║
║ bob.johnson@co...   ║ ─────   ║ ─────   ║ ─────   ║ Team: VAPT     ║
║ [View Details] [👤] ║         ║         ║         ║ Avg Time: 5.2  ║
╚═════════════════════╩═════════╩═════════╩═════════╩═════════════════╝

Showing 1-3 of 12 Engineers  [< 1 2 3 4 >]

╔═══════════════════════════════════════════════════════════════════════╗
║ PENDING REVIEWS (Not Closed)                [Sort↕] [Filter] [Export]║
╠══════════════╦═══════════╦═══════╦════════╦══════════╦═══════════════╣
║ Engineer     ║ Feature   ║ Team  ║ Phase  ║ Status   ║ Days Pending  ║
╠══════════════╬═══════════╬═══════╬════════╬══════════╬═══════════════╣
║ John Smith   ║ Auth Mod  ║ AppSc ║ Design ║🔵 Open  ║ 5 days 🟢     ║
║              ║ Platform  ║ urity ║        ║          ║ (5 days)      ║
║ [View] [Edit]║           ║       ║        ║          ║ [ADO Link]    ║
╠══════════════╬═══════════╬═══════╬════════╬══════════╬═══════════════╣
║ Jane Doe     ║ API v2    ║ Netw. ║ Dev    ║🟣 Started║ 2 days 🟢    ║
║              ║ Services  ║ ork   ║        ║          ║ (2 days)      ║
║ [View] [Edit]║           ║       ║        ║          ║ [ADO Link]    ║
╠══════════════╬═══════════╬═══════╬════════╬══════════╬═══════════════╣
║ John Smith   ║ Analytics ║ AppSec║ Test   ║🟠 In Prog║ 12 days 🔴   ║
║              ║ Dashboard ║       ║        ║          ║ (⚠️ Overdue)  ║
║ [View] [Edit]║           ║       ║        ║          ║ [ADO Link]    ║
╚══════════════╩═══════════╩═══════╩════════╩══════════╩═══════════════╝

Showing 1-3 of 45 pending reviews  [< 1 2 3 ... >]

Legend:
🔵 = Blue (Open)      🟣 = Purple (Started)   🟠 = Orange (In Progress)
🟢 = Green (OK)       🟡 = Yellow (Caution)   🔴 = Red (Overdue)
```

---

### 1.2 Individual Engineer Detail View

```
╔═══════════════════════════════════════════════════════════════════════╗
║ SSDLC Portal > Engineers > John Smith's Dashboard                     ║
╚═══════════════════════════════════════════════════════════════════════╝

┌───────────────────────────────────────────────────────────────────────┐
│ 👤 JOHN SMITH                              📧 john.smith@company.com  │
│ ────────────────────────────────────────────────────────────────────── │
│ Role: Reviewer  │ Team: AppSec  │ Active Since: Jan 2024              │
│ Phone: +1-555-1234                                                    │
└───────────────────────────────────────────────────────────────────────┘

┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Performance Score  ┃ Completion Rate   ┃ Workload Status       ┃
┃ ─────────────────  ┃ ──────────────    ┃ ───────────────────   ┃
┃      8.5/10        ┃      75% ⬆️       ┃ BALANCED ✓            ┃
┃ Above team avg     ┃ +5% vs last month ┃ 6 active reviews      ┃
┗━━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━━━━━━━┛

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ REVIEW STATUS BREAKDOWN (Last 7 Days)                          ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃                                                                ┃
┃  Open    Started   In Progress   Approved   Declined          ┃
┃   2 📊      1 📊        3 📊        8 ✅       1 ❌            ┃
┃   [████]   [██]      [██████]    [████████]  [█]             ┃
┃                                                                ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ TIME METRICS (From ADO Tasks)                                  ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃                                                                ┃
┃  Max Time   │  Min Time   │  Avg Time   │  Total Time         ┃
┃  48.5 hrs   │  2.5 hrs    │  12.3 hrs   │  221.4 hrs          ┃
┃    ⬆️       │    ⬇️       │    ➡️       │    📈               ┃
┃ [Graph]     │ [Graph]     │ [Graph]     │ [Graph]             ┃
┃                                                                ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ TREND ANALYSIS (Last 30 Days)                                  ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃                                                                ┃
┃  Completion Rate Trend                                        ┃
┃  ┌─────────────────────────────────────────┐                 ┃
┃  │70%  ╭─────╮                             │                 ┃
┃  │60%  │     ╰────────╮     ╭───╮          │                 ┃
┃  │50%  │             ╰──╭──╯   ╰──╮       │                 ┃
┃  │40%  │                        │  75%→   │ (Today)          ┃
┃  │30%  │                                   │                 ┃
┃  └─────────────────────────────────────────┘                 ┃
┃    Mar 4  Mar 11  Mar 18  Mar 25  Apr 1                       ┃
┃                                                                ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

╔═══════════════════════════════════════════════════════════════════════╗
║ REVIEW HISTORY (All Time)                                            ║
╠═════╦═════════════════╦═══════╦════════╦═════════╦═════════════════╣
║ ID  ║ Feature         ║ Team  ║ Phase  ║ Status  ║ Days to Complete║
╠═════╬═════════════════╬═══════╬════════╬═════════╬═════════════════╣
║ #1  ║ Authentication  ║AppSec ║ Design ║ ✅ Appr ║ 5 days          ║
║ #2  ║ API v2 Services ║ Netw  ║ Dev    ║ ✅ Appr ║ 8 days          ║
║ #3  ║ Dashboard Ctrl  ║AppSec ║ Test   ║ ✅ Appr ║ 3 days          ║
║ #4  ║ Analytics Mod   ║AppSec ║ Deploy ║ 🟠In Pr ║ (Active)        ║
║ #5  ║ Reporting Tool  ║ Netw  ║ Maint  ║ 🔵 Open ║ (Active)        ║
╚═════╩═════════════════╩═══════╩════════╩═════════╩═════════════════╝

[Back to Engineers List]
```

---

## 2. User Flow Diagrams

### 2.1 Main Dashboard Flow

```
START
  │
  ├─→ [View Engineers List Page]
  │    │
  │    ├─→ [Select Date Filter]
  │    │    ├─→ Reload Metrics ✓
  │    │    └─→ Update Tables ✓
  │    │
  │    ├─→ [Select Engineer Filter]
  │    │    ├─→ Filter Tables ✓
  │    │    └─→ Show Matching Data ✓
  │    │
  │    ├─→ [Click Engineer Name]
  │    │    └─→ Navigate to [Engineer Detail Page]
  │    │         │
  │    │         ├─→ [View Full Profile]
  │    │         ├─→ [See Trend Charts]
  │    │         ├─→ [View Review History]
  │    │         └─→ [Back to List]
  │    │
  │    ├─→ [Click Pending Review]
  │    │    └─→ Navigate to [Review Detail Page]
  │    │
  │    └─→ [Click Export]
  │         ├─→ Show Format Options [CSV/PDF]
  │         └─→ Download File ✓
  │
  └─→ END
```

### 2.2 Filter Interaction Flow

```
          ┌─────────────────────┐
          │   Initial Page      │
          │   (Default Filters) │
          └──────────┬──────────┘
                     │
         ┌───────────┴───────────┐
         │                       │
         ▼                       ▼
    [Date Filter]          [Engineer Filter]
         │                       │
    ┌────┴────┐             ┌────┴────┐
    │          │             │          │
    ▼          ▼             ▼          ▼
Last Week  Monthly      All Eng    Specific
    │          │             │          │
    │          │             │          │
    └──────┬───┴────┬────────┴──────┬───┘
           │        │               │
           └────────┼───────────────┘
                    │
                    ▼
            [Apply All Filters]
                    │
        ┌───────────┴───────────┐
        │                       │
        ▼                       ▼
    [Update Tables]       [Update Metrics]
        │                       │
        └───────────┬───────────┘
                    │
                    ▼
              [Show Results]
```

---

## 3. Interactive Component Specifications

### 3.1 Date Filter Component

```
Component: Date Range Selector
Location: Filter Bar (sticky at top)
Type: Dropdown + Date Picker

Visual States:

DEFAULT (Closed):
┌──────────────────────────┐
│ 📅 Last 7 Days           ▼│  ← Click to expand
└──────────────────────────┘

EXPANDED (Open):
┌──────────────────────────┐
│ ✓ Last 7 Days            │
│   Last 30 Days           │
│   Last 3 Months          │
│   This Year              │
│   All Time               │
│   ───────────────────    │
│   📅 Custom Date Range   │
└──────────────────────────┘

CUSTOM DATE PICKER:
┌─────────────────────────────┐
│ From: [MM/DD/YYYY]  🗓      │
│ To:   [MM/DD/YYYY]  🗓      │
│ [Apply] [Cancel]            │
└─────────────────────────────┘
```

### 3.2 Engineer Multi-Select Component

```
Component: Engineer Name Selector
Type: Multi-select dropdown with search

CLOSED STATE:
┌──────────────────────────────────────────┐
│ 👤 All Engineers                    [×] ▼│
└──────────────────────────────────────────┘

OPEN STATE:
┌──────────────────────────────────────────┐
│ 🔍 Search engineer name...               │
├──────────────────────────────────────────┤
│ ☑ Select All (12)                        │
│ ────────────────────────────────         │
│ ☐ John Smith       (6 reviews)           │
│ ☑ Jane Doe         (8 reviews)           │
│ ☑ Bob Johnson      (3 reviews)           │
│ ☐ Alice Williams   (5 reviews)           │
│ ☐ Charlie Brown    (2 reviews)           │
│ ────────────────────────────────         │
│         [Apply] [Clear]                  │
└──────────────────────────────────────────┘

SELECTED STATE (Multiple):
┌──────────────────────────────────────────┐
│ 👤 3 Engineers Selected            [×] ▼│
│ [Jane] [Bob] [Charlie] [more ▼]         │
└──────────────────────────────────────────┘
```

### 3.3 Status Filter Component

```
Component: Review Status Multi-Checkbox
Type: Collapsible filter group

CLOSED:
┌────────────────────────────┐
│ 📊 Status Filter       [+] │
└────────────────────────────┘

EXPANDED:
┌────────────────────────────┐
│ ✓ Open (2)                │
│ ✓ Started (1)             │
│ ✓ In Progress (3)         │
│ ☐ Approved (10)           │
│ ☐ Declined (2)            │
│ ☐ Review (0)              │
│ ☐ Closed (6)              │
├────────────────────────────┤
│ [Select All] [Clear All]   │
└────────────────────────────┘
```

---

## 4. Responsive Design Specifications

### 4.1 Desktop View (≥992px)

```
┌──────────────────────────────────────────────────────────┐
│  Header & Navigation                                     │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  Filter Bar (full width, sticky)                        │
│  [Date] [Engineer] [Team] [Status] [Export] [Refresh]  │
│                                                          │
│  ┌──────────────┬──────────────┬──────────────┐         │
│  │  KPI Card 1  │  KPI Card 2  │  KPI Card 3  │         │
│  └──────────────┴──────────────┴──────────────┘         │
│                                                          │
│  ┌────────┬────────┬────────┬────────┬────────┐         │
│  │Status1 │Status2 │Status3 │Status4 │Status5 │         │
│  └────────┴────────┴────────┴────────┴────────┘         │
│                                                          │
│  ┌──────────────────────────────────────────────┐       │
│  │  Engineers Performance Table (full width)    │       │
│  │  [Sortable] [Paginated] [Searchable]        │       │
│  └──────────────────────────────────────────────┘       │
│                                                          │
│  ┌──────────────────────────────────────────────┐       │
│  │  Pending Reviews Table (full width)         │       │
│  │  [Sortable] [Paginated] [Exportable]        │       │
│  └──────────────────────────────────────────────┘       │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### 4.2 Tablet View (768-992px)

```
┌──────────────────────────────────────┐
│  Header & Navigation                 │
├──────────────────────────────────────┤
│                                      │
│  Filter Bar (horizontal scroll)      │
│  [Date] [Engineer] [Team] [Status]   │
│  [Export] [Refresh]                 │
│                                      │
│  ┌───────────────┬───────────────┐  │
│  │  KPI Card 1   │  KPI Card 2   │  │
│  ├───────────────┼───────────────┤  │
│  │  KPI Card 3   │  KPI Card 4   │  │
│  └───────────────┴───────────────┘  │
│                                      │
│  ┌─────────────────────────────────┐ │
│  │ Status Breakdown (grid)         │ │
│  │ [⬄ Scroll horizontally]        │ │
│  └─────────────────────────────────┘ │
│                                      │
│  ┌─────────────────────────────────┐ │
│  │ Engineers Table (⬄ scroll)      │ │
│  │ [Responsive columns]            │ │
│  └─────────────────────────────────┘ │
│                                      │
│  ┌─────────────────────────────────┐ │
│  │ Pending Reviews (⬄ scroll)      │ │
│  └─────────────────────────────────┘ │
│                                      │
└──────────────────────────────────────┘
```

### 4.3 Mobile View (<768px)

```
┌────────────────────────┐
│  Mobile Navigation ☰   │
├────────────────────────┤
│                        │
│  Filter Bar (Collapse) │
│  [Filters] ▼           │
│                        │
│  [📊 KPI Carousel]     │
│  < Card 1 | Card 2 >   │
│                        │
│  [📊 KPI Carousel]     │
│  < Card 3 | Card 4 >   │
│                        │
│  ┌────────────────────┐│
│  │ Status Breakdown   ││
│  │ (stacked, compact) ││
│  └────────────────────┘│
│                        │
│  ┌────────────────────┐│
│  │ Engineers Table    ││
│  │ Card View (list)   ││
│  │                    ││
│  │ [Engineer 1]       ││
│  │ Open: 2, St: 1     ││
│  │ [Details]          ││
│  │                    ││
│  │ [Engineer 2]       ││
│  │ Open: 1, St: 2     ││
│  │ [Details]          ││
│  └────────────────────┘│
│                        │
│  ┌────────────────────┐│
│  │ Pending Reviews    ││
│  │ Card View          ││
│  └────────────────────┘│
│                        │
└────────────────────────┘
```

---

## 5. Color & Typography Guidelines

### 5.1 Color Palette

```
Review Status Colors:
┌───────────────────────────────────────────┐
│ Open         #0D6EFD (Bootstrap Primary)  │ 🔵
│ Started      #4711F6 (Indigo)             │ 🟣
│ In Progress  #FF9800 (Orange)             │ 🟠
│ Approved     #28A745 (Success/Green)      │ 🟢
│ Declined     #DC3545 (Danger/Red)         │ 🔴
│ Review       #6F42C1 (Purple)             │ 🪻
│ Closed       #6C757D (Secondary/Gray)     │ ⚪
└───────────────────────────────────────────┘

Metric Card Colors:
┌───────────────────────────────────────────┐
│ Primary KPI        #0D6EFD (Blue)         │
│ Success/Completed  #28A745 (Green)        │
│ Warning/Pending    #FFC107 (Yellow)       │
│ Danger/Overdue     #DC3545 (Red)          │
│ Neutral/Other      #6C757D (Gray)         │
└───────────────────────────────────────────┘

Neutral Colors:
┌───────────────────────────────────────────┐
│ Background        #F8F9FA (Light Gray)    │
│ Card Background   #FFFFFF (White)         │
│ Border            #DEE2E6 (Subtle Gray)   │
│ Text Primary      #212529 (Dark Gray)     │
│ Text Secondary    #6C757D (Medium Gray)   │
└───────────────────────────────────────────┘
```

### 5.2 Typography

```
Headings:
- Page Title       Font-size: 2rem (32px)   Weight: 700 (Bold)
- Section Title    Font-size: 1.5rem (24px) Weight: 600 (SemiBold)
- Subsection       Font-size: 1.25rem (20px) Weight: 600

Body Text:
- Default          Font-size: 1rem (16px)   Weight: 400 (Normal)
- Small            Font-size: 0.875rem (14px) Weight: 400
- Extra Small      Font-size: 0.75rem (12px) Weight: 400

Numbers/Metrics:
- Large Number     Font-size: 2.5rem (40px) Weight: 700 (Bold)
- Medium Number    Font-size: 1.5rem (24px) Weight: 600
- Small Number     Font-size: 1rem (16px)   Weight: 600

Font Family:
- Primary: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif
- Monospace: 'SF Mono', Monaco, 'Cascadia Code', 'Roboto Mono', Courier, monospace
```

---

## 6. Animation & Micro-interactions

### 6.1 Transitions

```
Filter Change:
- Duration: 300ms
- Easing: ease-in-out
- Effect: Fade in/out for table updates

Hover Effects:
- Card Hover: Subtle shadow lift (box-shadow increase)
  Duration: 150ms, Easing: ease-out
- Row Hover: Light background color change
  Duration: 100ms, Easing: ease-out
- Button Hover: Scale 1.05, shadow increase
  Duration: 150ms, Easing: ease-out

Loading States:
- Skeleton Loader: Pulse animation
  Duration: 1.5s, Infinite, ease-in-out
- Spinner: Rotate animation
  Duration: 1s, Infinite, linear
```

### 6.2 Feedback Messages

```
Success:
┌─────────────────────────────────────┐
│ ✓ Data updated successfully         │ (auto-dismiss after 3s)
└─────────────────────────────────────┘
Color: Green (#28A745)

Error:
┌─────────────────────────────────────┐
│ ✗ Failed to load data. Retry?      │
│ [Retry] [Dismiss]                   │
└─────────────────────────────────────┘
Color: Red (#DC3545)

Loading:
┌─────────────────────────────────────┐
│ ⟳ Loading metrics... (don't close) │
└─────────────────────────────────────┘
Color: Blue (#0D6EFD)

Info:
┌─────────────────────────────────────┐
│ ℹ Last updated: 2 minutes ago       │
└─────────────────────────────────────┘
Color: Gray (#6C757D)
```

---

## 7. Accessibility Features

### 7.1 ARIA Labels & Roles

```html
<!-- Filter Group -->
<fieldset role="group" aria-labelledby="filter-heading">
  <legend id="filter-heading">Filter Options</legend>
  <label for="date-filter">Date Range</label>
  <select id="date-filter" aria-describedby="date-help">
    ...
  </select>
  <span id="date-help">Select the time period for metrics</span>
</fieldset>

<!-- Metric Card with Live Region -->
<div class="metric-card" aria-live="polite" aria-atomic="true">
  <h3>Total Assigned</h3>
  <div class="metric-value" tabindex="0">24</div>
  <p class="metric-description">All reviews ever assigned</p>
</div>

<!-- Table with Sorting -->
<table role="grid" aria-label="Engineers Performance">
  <thead>
    <tr>
      <th role="columnheader">
        <button aria-sort="ascending">Engineer Name</button>
      </th>
      ...
    </tr>
  </thead>
</table>

<!-- Loading State -->
<div role="status" aria-live="polite" aria-busy="true">
  <span class="spinner" aria-label="Loading"></span>
  Loading data...
</div>
```

### 7.2 Keyboard Navigation

```
Tab Order:
1. Filter Date Selector
2. Engineer Filter Dropdown
3. Team Filter Dropdown
4. Status Filter Checkboxes
5. Export Button
6. Refresh Button
7. [Clear Filters] Button
8. Table Rows (Tab through)
9. Table Sort Buttons
10. Pagination Links

Keyboard Shortcuts:
Ctrl+E  → Export Data
Ctrl+R  → Refresh (cleared after action)
Escape  → Close Dropdowns
Enter   → Select/Submit
Space   → Toggle Checkboxes
Arrow Keys → Navigate Tables (if focus)
```

---

## 8. Error & Empty States

### 8.1 Empty State

```
┌───────────────────────────────────────────────┐
│                                               │
│             📭 No Data Available              │
│                                               │
│   No engineers or reviews match your filters │
│                                               │
│   Try:                                        │
│   • Adjusting date range                      │
│   • Changing engineer filter                  │
│   • Clearing status filter                    │
│                                               │
│   [Clear All Filters] [Go Back]              │
│                                               │
└───────────────────────────────────────────────┘
```

### 8.2 Error State

```
┌───────────────────────────────────────────────┐
│                                               │
│             ⚠️ Error Loading Data              │
│                                               │
│   "Failed to fetch engineers metrics"        │
│   "Error Code: 500"                          │
│                                               │
│   This might be a temporary issue.            │
│   Please try again in a few moments.         │
│                                               │
│   [Try Again] [Contact Support]              │
│                                               │
└───────────────────────────────────────────────┘
```

### 8.3 No Permission State

```
┌───────────────────────────────────────────────┐
│                                               │
│             🔒 Access Denied                   │
│                                               │
│   You don't have permission to view this     │
│   engineer's data.                            │
│                                               │
│   If you believe this is incorrect,          │
│   please contact your team administrator.   │
│                                               │
│   [Go Back] [Contact Admin]                  │
│                                               │
└───────────────────────────────────────────────┘
```

---

## Document Control

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-03-18 | Initial mockup design |

---

**Design Mockups End**
