# מדריך אלגוריתמי ומתמטי מקיף: פלטפורמת Surprisal Analysis (SA) לזיהוי סט מינימלי של חתימות (ES)
# Comprehensive Algorithmic & Mathematical Guide: Surprisal Analysis (SA) – Minimal Exact Sign Signatures (ES) Platform

מסמך זה מציג הסבר מלא ומפורט **בעברית ובאנגלית** על המתודולוגיה המתמטית, שלבי האלגוריתם, ההתמודדות עם דאטה-סטים בכל סדר גודל (מפאנלים ממוקדים של עשרות חלבונים ועד דאטה-סטים של 20,000+ גנים), ומבנה קבצי הפלט של הפלטפורמה.

---

## חלק א': מדריך מלא בעברית (Hebrew Guide)

### 1. מטרת הפלטפורמה והאתגר החישובי
הפלטפורמה מקבלת **כל אוסף של דאטה-סטים שעברו אנליזת הפתעה (Surprisal Analysis - SA)** וחולקים ביניהם חלבונים או גנים משותפים (למשל פרוטאומיקה, טרנסקריפטומיקה / RNA-Seq, דאטה-סטים קליניים כגון TCGA, או מדידות ברמת התא הבודד).

בכל דאטה-סט שעבר Surprisal Analysis מתקבלים וקטורי תהליכים ביולוגיים בלתי-תלויים ($G_1, G_2, \dots, G_K$). בכל וקטור $G_k$, הגנים או החלבונים בעלי המשקל המשמעותי ביותר ("הזנבות" – Tails) נושאים כיוון פעילות מוגדר:
* **סימן חיובי (`+` / $G+$):** גנים או חלבונים בביטוי-יתר (Upregulated) בתהליך.
* **סימן שלילי (`-` / $G-$):** גנים או חלבונים בדיכוי (Downregulated) בתהליך.

**המטרה המרכזית:**  
למצוא **קבוצה מינימלית ונקייה מסתירות של חתימות סימנים מדויקות (Exact Sign Signatures - ES)** שחוזרת על עצמה על פני הדאטה-סטים השונים, כך שבאמצעות מספר קטן של חתימות משותפות נוכל לתאר, לכסות ולשחזר (לפי מדד $R^2$) את כלל וקטורי ה-$G$ של כל הדאטה-סטים.

---

### 2. פירוק Surprisal Analysis ומשקלי השונות $w(g)$
עבור מטריצת ביטוי $X$ (בגודל $N_{\text{features}} \times N_{\text{samples/cells}}$) בכל דאטה-סט, הפירוק הלוגריתמי לפי Surprisal Analysis מוגדר כ:
$$\ln(X_{i,j}) = \sum_{\alpha=0}^K G_{i,\alpha} \cdot L_{j,\alpha} = \left( G \times L^T \right)_{i,j}$$

* **מצב שיווי המשקל ($\alpha = 0$, וקטורי $G_0, L_0$):** המצב הבסיסי היציב המשותף לדגימות/תאים.
* **תהליכי הסטייה ($\alpha \ge 1$, וקטורי $G_\alpha, L_\alpha$):** אילוצים ותהליכים ביולוגיים פעילים המטים את המערכת משיווי משקל.
* **משקל השונות של כל וקטור $w(g)$:** תרומתו היחסית של וקטור $G_k$ לסך אנרגיית הסטייה בדאטה-סט מחושבת מתוך אמפליטודות ה-$L$:
  $$w(g_k) = \frac{\|L_k\|^2}{\sum_{\alpha \ge 1} \|L_\alpha\|^2}, \quad \|L_k\|^2 = \sum_j L_{j,k}^2$$

---

### 3. זיהוי זנבות אוטומטי בשיטת המרפק הגיאומטרי (`find_tails_geometric`) ואינווריאנטיות להיפוך סימן ($ES \equiv -ES$)
1. **זיהוי זנבות אוטומטי במרפק גיאומטרי (`find_tails_geometric` / `tail_proteins`):** במקום סף טעינה קבוע (כגון $|G| \ge 0.05$), לכל וקטור $G_k$ מתבצע מיון ערכים, איתור נקודת חציית האפס (`find_zero_crossing`), ומציאת **נקודת המרפק (Elbow)** הרחוקה ביותר מהישר המחבר את נקודות הקצה (בצירים מנורמלים ל-$[0,1]$) בנפרד בחצי השלילי (`bottom_idx`) ובחצי החיובי (`top_idx`), בגבולות `min_tail_pct=0.5%` עד `max_tail_pct=20.0%` לכל צד. כך גודל הזנב נקבע אדפטיבית מהתפלגות הדאטה בכל וקטור.
2. **אינווריאנטיות להיפוך סימן ($ES \equiv -ES$):** בפירוק וקטורים עצמיים (SVD), מתקיים השוויון המתמטי:
   $$G_k \times L_k^T = (-G_k) \times (-L_k)^T$$
   כלומר, חתימה שבה `GeneA(+) | GeneB(-)` שקולה לחלוטין לחתימה ההפוכה `GeneA(-) | GeneB(+)` (ההבדל מתבטא רק בסימן האמפליטודה $L_k$). לכן, האלגוריתם מנרמל כל חתימה ל**צורה קנונית אחידה (Canonical Form)**: הגנים ממוינים אלפביתית, ואם הגן הראשון נושא סימן `-`, כל הסימנים בחתימה מתהפכים. פעולה זו מונעת כפילויות מיותרות.

---

### 4. כלל האורתוגונליות, ההכלה המלאה ואפס הסתירות (Orthogonal Full-ES Containment)
כאשר בודקים האם חתימה מועמדת $\text{ES}$ באורך $k$ מכסה וקטור $G$:
1. **אורתוגונליות בתוך הדגימה:** מכיוון שווקטורי ה-$G$ באותה דגימה הם בלתי תלויים ואורתוגונליים זה לזה בפירוק ה-SA, **כל $k$ הסמנים של ה-ES חייבים להופיע באותו וקטור $G$ בודד** (אסור לשלב סמנים מ-$G_1$ ומ-$G_3$ בתוך אותה דגימה; מותר שה-ES יופיע ב-$G_1$ בדגימה אחת וב-$G_3$ בדגימה אחרת).
2. **הכלה מלאה ($P_{\text{ES}} \subseteq P_G$):** **כל $k$ הגנים/חלבונים של החתימה** חייבים להופיע בזנב של אותו וקטור $G$ (אין התאמות חלקיות).
3. **התאמה ישרה (`+` Direct Match) או הפוכה (`-` Inverse Match):** כל $k$ הסמנים בעלי סימן זהה או סימן הפוך במדויק. אם חסר סמן או קיימת סתירת סימן – ההתאמה נפסלת מיד.

---

### 5. מנוע כריית חתימות דינמי ומותאם עומס חישובי (Adaptive Mining Engine)
אחת השאלות המרכזיות בניתוח נתונים אומיים רחבי-היקף היא: **כיצד האלגוריתם מתמודד עם דאטה-סטים בכל סדר גודל?**

הפלטפורמה מציעה למשתמש שליטה מלאה בשיטת הכרייה:
1. **מצב Auto (איזון עומסים דינמי):** המערכת מחשבת במדויק את עומס הצירופים הכולל:
   $$\text{Total Subsets} = \sum_{g} \sum_{k=L_{\min}}^{L_{\max}} \binom{|G_g|}{k}$$
   * אם מרחב הצירופים הוא עד **3,500,000** (מנייה מהירה ממוינת-פעם-אחת המסתיימת בשניות בודדות), מתבצעת **מנייה קומבינטורית מדויקת ומלאה (Exact Enumeration)**.
   * אם המרחב חורג מסף זה (בפאנלים של אלפי גנים שבהם מנייה נאיבית תוביל לקריסת זיכרון), המערכת עוברת אוטומטית ובאופן שקוף ל**כריית חיתוכים זוגיים עקבי-סימן (Sign-Consistent Intersection Mining)**.
2. **מצב Force Exact Combinatorial:** כפיית מנייה קומבינטורית מלאה לכלל הווקטורים.
3. **מצב Force Fast Intersection Mining:** כפיית כריית חיתוכים זוגיים מהירה:
   מתמטית, כל חתימת $\text{ES}$ החוזרת בלפחות שני וקטורי $G$ ($G_a$ ו-$G_b$) חייבת להיות מוכלת ב**חיתוך עקבי-הסימן** ביניהם:
   $$I_+(G_a, G_b) = \{p \in G_a \cap G_b \mid \text{sign}_a(p) = \text{sign}_b(p)\}$$
   $$I_-(G_a, G_b) = \{p \in G_a \cap G_b \mid \text{sign}_a(p) = -\text{sign}_b(p)\}$$
   חישוב החיתוכים הישרים וההפוכים מתבצע בסיבוכיות פולינומית מהירה ($O(N_G^2 \cdot |G|)$) ומאתר תוך שניות בודדות חתימות משותפות בכל סדר גודל.

---

### 6. גזירה סטטיסטית אוטומטית של $L_{\min}$ ו-$r_{\min}$ (`v4.0`), בחירת נציג Best-Fit וחד-ערכיות 1:1
במקום לקבוע פרמטרים שרירותיים מראש (כגון טווח אורך `3–8` וסף חזרתיות `>= 2`), הפלטפורמה מציעה כברירת מחדל מצב **Auto (סטטיסטי)** הגוזר אותם ישירות מהדאטה (לצד מצב **Manual** לבחירה ידנית):
* **קביעת אורך ES מינימלי (`compute_min_es_length`) ו-$L_{\max} = \max\text{ tail}$:** לכל אורך מועמד $L \ge 2$, הסתברות ההתאמה המקרית לווקטור $G$ בעל זנב בגודל $t$ בפאנל של $N$ סמנים היא $P_g(L) = \frac{\binom{t}{L}}{\binom{N}{L}} \cdot 2^{1-L}$, והסתברות ההתאמה לדגימה היא $P_{\text{ds}}(L) = 1 - \prod_g (1 - P_g(L))$. נבחר $L_{\min}$ הקטן ביותר שעבורו $\max_{\text{ds}} P_{\text{ds}}(L) \le \alpha$ (ברירת מחדל $\alpha=0.05$), ו-$L_{\max}$ נקבע אוטומטית לגודל הזנב המקסימלי בדאטה.
* **קביעת סף חזרתיות מינימלי (`compute_min_recurrence`) ותיקון בונפרוני:** באמצעות תכנות דינמי פואסון-בינומי מדויק על ערכי $\{P_{\text{ds}}\}$ מחושבת ההתפלגות $P(X \ge r)$ של מספר הדגימות שבהן חתימה אקראית צפויה להופיע. תחת תיקון בונפרוני ל-$M$ חתימות מועמדות שנכרו, נבחר $r_{\min}$ הקטן ביותר המקיים $P(X \ge r) \le \alpha / M$.
* **חד-ערכיות 1-ל-1 בתוך כל דגימה:** כל ES משויך **לכל היותר לווקטור $G$ אחד בכל דגימה** (ללא קשר לכיוון `+` או `-`, שכן כיוון אחד אינו יכול להקביל לשני וקטורים אורתוגונליים), וכל וקטור $G$ משויך **לכל היותר ל-ES אחד** (מותר שיופיעו כמה ES שונים באותה דגימה, כל אחד על וקטור $G$ אחר).
* **בחירת הווקטור המייצג במהלך האלגוריתם לפי טיב ההתאמה (`compute_es_g_fit`):** כאשר ES מתאים ליותר מווקטור $G$ פנוי אחד באותה דגימה, הווקטור המייצג נבחר **במהלך האלגוריתם עצמו** לפי טיב ההתאמה הטוב ביותר בסדר הלקסיקוגרפי הבא:
  1. יחס חפיפה (Jaccard תחת הכלה מלאה): $\text{Overlap}(e,g) = \frac{|P_e|}{|P_g|}$.
  2. יחס אנרגיית הזנב: $\text{Energy}(e,g) = \frac{\sum_{p \in P_e} |G_p|^2}{\sum_{p \in P_g} |G_p|^2}$.
  3. עוצמת טעינה ממוצעת על סמני החתימה: $\overline{|G|}_{P_e}$.
* **פונקציית מטרה ועצירה טבעית ב-$r < r_{\min}$:** באמצעות **ערימת מקסימום עדכנית מדויקת (Exact Incremental Dirty-Set Max-Heap)** נבחרת בכל צעד החתימה הממקסמת $\text{Score}(\text{ES}) = \left[ \sum_{g \in \text{New}(\text{ES})} w(g) \right] \times \sqrt{|\text{New}(\text{ES})|}$ (עם שבירת שוויון לטובת טיב התאמה ממוצע גבוה יותר ואורך חתימה גדול יותר). האלגוריתם **עוצר מיד** ברגע שאין עוד ES שחוזר בלפחות $r_{\min}$ דגימות שונות (אין כפיית כיסוי 100%).

---

### 7. מדדים מדויקים על הווקטורים המייצגים בלבד (Coverage, Variance & $R^2$)
כל מדדי הפלט — אחוז כיסוי וקטורי ה-$G$, אחוז השונות המוסברת, ודיוק השחזור $R^2$ — מחושבים **אך ורק על הווקטורים המייצגים** שהאלגוריתם זיהה והקצה בפועל (בהתאמה מלאה 1-ל-1 לתאי `ES_Conflict_Free_Matrix`):
1. **$R^2_{\text{full}}$:** איכות השחזור של מטריצת הנתונים $\ln(X)$ תוך שימוש בכל וקטורי ה-$G$ הפעילים של הדגימה.
2. **$R^2_{\text{optimal}}$:** איכות השחזור תוך שימוש **אך ורק בווקטורי ה-$G$ המייצגים שהוקצו ע"י האלגוריתם**.
3. **אובדן הדחיסה ($\Delta R^2 = R^2_{\text{full}} - R^2_{\text{optimal}}$):** ערך של $\Delta R^2 < 0.05$ מעיד על שחזור באיכות גבוהה (High Fidelity). עבור קבצי זנבות בלבד (ללא מטריצת $L$), מדדי ה-$R^2$ מדווחים בשקיפות כ-`N/A`.

---

### 8. מבנה קבצי הפלט הממוקדים (Streamlined Deliverables)
הפלטפורמה מייצרת מערכת קבצים נקייה, ללא כפילויות וללא מידע עודף:
1. **`Optimal_ES_Result.xlsx` (קובץ המאסטר המרכזי – 5 גיליונות ממוקדים):**
   * `Summary`: סיכום פרמטרי ההרצה, נתוני הבדיקה המקדימה וכל מדדי הכיסוי וה-$R^2$.
   * `Optimal_ES_SetCover`: הטבלה המרכזית של חתימות ה-ES שנבחרו, אורך החתימה, מספר הווקטורים שכוסו (ישר `+` והפוך `-`), והכיסוי והשונות המצטברים.
   * `ES_Conflict_Free_Matrix`: מטריצת הקצאה נקייה מסתירות (דאטה-סטים × חתימות ES) המראה איזה וקטור $G$ (ובאיזה כיוון) מוקצה לכל ES.
   * `Per_Dataset_Coverage_and_R2`: גיליון מאוחד המרכז לכל דאטה-סט את אחוזי הכיסוי, השונות, ציוני ה-$R^2$ המלא והאופטימלי, ורשימת ה-ES שהוקצו לו.
   * `Per_G_Coverage_Detail`: פירוט מלא ברמת כל וקטור $G$ בודד (ה-ES שהוקצה לו, כיוון ההתאמה, אחוז החפיפה והגנים/חלבונים המשותפים).
2. **`Analysis_Summary_Report.html` (דוח מסכם חזותי):** קובץ HTML עצמאי הכולל את פרמטרי ההרצה, כרטיסי המדדים, גרף עמודות של ה-ES, מפת חום (Heatmap) של מטריצת ההקצאה, והטבלאות המרכזיות.
3. **קבצים משלימים (אופציונליים):**
   * `Anchor_Strategies_Comparison.xlsx`: גיליון השוואה מרוכז בין 5 אסטרטגיות עוגן שונות.
   * `ES_Combinations.csv`: קטלוג החתימות שנכרו אשר חוזרות בלפחות 2 וקטורי $G$ (ללא צירופים בודדים שמופיעים בווקטור אחד בלבד).

---

### 11. מדריך חזותי של ממשק המשתמש (Visual Interface Walkthrough)

להלן צילומי מסך באיכות גבוהה המדגימים את חוויית המשתמש בפלטפורמה:

#### שלב 1: הצגת הפלטפורמה, אילוסטרציה מתודולוגית והנחיות (Step 1)
מסך הפתיחה כולל תיאור של מתודולוגיית ה-Surprisal Analysis, אילוסטרציה גרפית של דחיסת וקטורי ה-G לסט חתימות מינימלי, הורדת תבניות דוגמה, וכפתור למעבר לשלב האנליזה.

| תצוגה באנגלית (English) | תצוגה בעברית |
| :---: | :---: |
| ![שלב 1 אנגלית](screenshots/01_step1_overview_en.png) | ![שלב 1 עברית](screenshots/02_step1_overview_he.png) |

#### שלב 2: בדיקה מקדימה אוטומטית (Pre-Flight Check) ופרמטרי הרצה (Step 2)
מיד לאחר העלאת הקבצים, המערכת מציגה סריקה סטטיסטית מלאה של הדאטה-סטים, כמות הווקטורים והחלבונים המשותפים, התפלגות זנבות ה-G, והערכת זמן ריצה. לכל פרמטר מוצמדת חלונית הסבר אינטראקטיבית (`ⓘ`).

| בדיקה מקדימה באנגלית | בדיקה מקדימה בעברית |
| :---: | :---: |
| ![שלב 2 בדיקה מקדימה אנגלית](screenshots/03_step2_precheck_en.png) | ![שלב 2 בדיקה מקדימה עברית](screenshots/04_step2_precheck_he.png) |

#### שלב 2: תוצאות האנליזה – תרשימים חזותיים, מפת חום (Heatmap) וקבצי פלט
הצגת כרטיסי המדדים המסכמים (כיסוי, שונות, $R^2$, שחזור מדויק), גרף עמודות אינטראקטיבי המציג את תרומת כל ES (ישר והפוך) לצד הכיסוי המצטבר, מפת חום צבעונית של הקצאת ה-ES לדאטה-סטים ללא סתירות, וכפתורי הורדה לקבצי הפלט ולדוח ה-HTML המסכם.

![תרשימים חזותיים ומפת חום](screenshots/05_step2_results_visual_charts_en.png)

#### שלב 2: טבלאות נתונים אינטראקטיביות
לשונית לצפייה, מיון וסינון של טבלאות הפלט המרכזיות ישירות בדפדפן (`Optimal_ES_SetCover`, `Per_Dataset_Coverage_and_R2`, `ES_Conflict_Free_Matrix`).

![טבלאות נתונים אינטראקטיביות](screenshots/06_step2_results_tables_en.png)

---

## Part B: Comprehensive Guide in English

### 1. Platform Scope & Scientific Objective
This platform accepts **any collection of datasets analyzed via Surprisal Analysis (SA)** that share common proteins or genes (proteomics, transcriptomics/RNA-seq, single-cell or bulk cohorts). It identifies a **minimal, conflict-free set of Exact Sign Signatures (ES)** that describes and reconstructs their unbalanced process vectors ($G_1, G_2, \dots, G_K$) while preserving regulatory polarity (`+` vs `-`).

### 2. Surprisal Analysis & Variance Weights $w(g)$
For an expression matrix $X$, log-expression is decomposed into the baseline state ($G_0, L_0$) and active biological constraints ($G_\alpha, L_\alpha$ for $\alpha \ge 1$):
$$\ln(X_{i,j}) = \sum_{\alpha=0}^K G_{i,\alpha} \cdot L_{j,\alpha}$$
Each process vector $G_k$ carries a normalized variance weight $w(g_k) = \|L_k\|^2 / \sum_{\alpha \ge 1} \|L_\alpha\|^2$.

### 3. Automatic Geometric Elbow Tails & Adaptive Candidate Mining
- **Geometric Elbow Tail Detection (`find_tails_geometric` / `tail_proteins`):** Replaces fixed `|G| >= 0.05` cutoffs by sorting each continuous $G$-vector around its zero-crossing and locating the geometric elbow point furthest from the chord on each side (bounded by `min_tail_pct=0.5%` to `max_tail_pct=20.0%`).
- **Auto (Dynamic Load Balancing):** Calculates exact combinatorial workload $\sum_{g} \sum_{k} \binom{|G|}{k}$. Up to `3,500,000` subsets, runs sorted-once exact enumeration in seconds. For high-dimensional panels, safely transitions to sign-consistent intersection mining in $O(N_G^2 \cdot |G|)$ time.
- **Force Exact Combinatorial / Force Fast Intersection Mining:** Full user override.

### 4. Orthogonal 1-to-1 Best-Fit Set Cover, Natural Stopping & Representative-Only Metrics
An ES of length $k$ matches a single $G$-vector within a sample **only via 100% full containment** ($P_{\text{ES}} \subseteq P_G$, zero partial matches, zero cross-vector mixing, zero sign contradictions). Within every sample, each ES maps to **at most one $G$-vector** and each $G$-vector maps to **at most one ES**. Whenever an ES matches multiple uncovered $G$-vectors in a sample, the representative is selected **during the algorithm by Best-Fit** (`compute_es_g_fit`: overlap ratio $|P_e|/|P_g|$ $\rightarrow$ tail energy alignment $\rightarrow$ loading magnitude). An Exact Incremental Dirty-Set Max-Heap solves the Hybrid Greedy objective $\text{Score}(\text{ES}) = [\sum w(g)] \times \sqrt{|\text{New}(\text{ES})|}$ and stops cleanly when no remaining ES recurs in $\ge 2$ distinct samples. Coverage, Variance, and $R^2$ are computed **strictly over the assigned representative $G$-vectors** (with honest `N/A` $R^2$ when `L`-matrices are absent).
