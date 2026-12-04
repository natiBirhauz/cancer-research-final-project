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

### 3. חילוץ זנבות ($G+ / G-$) ואינווריאנטיות להיפוך סימן ($ES \equiv -ES$)
1. **סף חיתוך (`Cutoff Loading |G| >= threshold`):** בכל וקטור $G_k$, רק גנים/חלבונים שערכם המוחלט עולה על הסף (למשל $|G_{i,k}| \ge 0.05$) נכללים בזנב הפעיל ומקבלים סימן `+` או `-`.
2. **אינווריאנטיות להיפוך סימן ($ES \equiv -ES$):** בפירוק וקטורים עצמיים (SVD), מתקיים השוויון המתמטי:
   $$G_k \times L_k^T = (-G_k) \times (-L_k)^T$$
   כלומר, חתימה שבה `GeneA(+) | GeneB(-)` שקולה לחלוטין לחתימה ההפוכה `GeneA(-) | GeneB(+)` (ההבדל מתבטא רק בסימן האמפליטודה $L_k$). לכן, האלגוריתם מנרמל כל חתימה ל**צורה קנונית אחידה (Canonical Form)**: הגנים ממוינים אלפביתית, ואם הגן הראשון נושא סימן `-`, כל הסימנים בחתימה מתהפכים. פעולה זו מונעת כפילויות מיותרות.

---

### 4. כלל ההכלה המלאה ואפס הסתירות (Full-ES Containment & Zero-Contradiction Rule)
כאשר בודקים האם חתימה מועמדת $\text{ES}$ באורך $k$ מכסה וקטור $G$:
1. **הכלה מלאה ($P_{\text{ES}} \subseteq P_G$):** **כל $k$ הגנים/חלבונים של החתימה** חייבים להופיע בתוך אותו וקטור $G$ (אין התאמות חלקיות כגון 2 מתוך 8).
2. **התאמה ישרה (`+` Direct Match):** לכל $k$ הגנים בחתימה יש **בדיוק אותו סימן** ב-$\text{ES}$ ובווקטור ה-$G$.
3. **התאמה הפוכה (`-` Inverse Match):** לכל $k$ הגנים בחתימה יש **סימן הפוך בדיוק** ב-$\text{ES}$ לעומת וקטור ה-$G$.
4. **פסילת סתירות:** אם חסר גן אחד מהחתימה, או אם אפילו גן אחד סותר את כיוון הסימן – ההתאמה נפסלת מיד עבור אותו וקטור $G$.

---

### 5. מנוע כריית חתימות דינמי ומותאם עומס חישובי (Adaptive Mining Engine)
אחת השאלות המרכזיות בניתוח נתונים אומיים רחבי-היקף היא: **כיצד האלגוריתם מתמודד עם דאטה-סטים בעלי אלפי גנים שבהם אורך החתימה המבוקש גדול (כגון 100 עד 1,000+)?**

כדי למנוע הגדרת ספים שרירותיים, הפלטפורמה מציעה למשתמש שליטה מלאה בשיטת הכרייה:
1. **מצב Auto (איזון עומסים דינמי):** המערכת מחשבת במדויק את עומס הצירופים הכולל:
   $$\text{Total Subsets} = \sum_{g} \sum_{k=L_{\min}}^{L_{\max}} \binom{|G_g|}{k}$$
   * אם מרחב הצירופים קטן מ-1,000,000 (חישוב שמסתיים בפחות מ-2 שניות וצורך פחות מ-150MB זיכרון), מתבצעת **מנייה קומבינטורית מדויקת ומלאה (Exact Enumeration)**.
   * אם המרחב חורג מסף זה (בפאנלים של אלפי גנים שבהם מנייה נאיבית תוביל לקריסת זיכרון), המערכת עוברת אוטומטית ובאופן שקוף ל**כריית חיתוכים זוגיים עקבי-סימן (Sign-Consistent Intersection Mining)**.
2. **מצב Force Exact Combinatorial:** כפיית מנייה קומבינטורית מלאה לכלל הווקטורים.
3. **מצב Force Fast Intersection Mining:** כפיית כריית חיתוכים זוגיים מהירה:
   מתמטית, כל חתימת $\text{ES}$ החוזרת בלפחות שני וקטורי $G$ ($G_a$ ו-$G_b$) חייבת להיות מוכלת ב**חיתוך עקבי-הסימן** ביניהם:
   $$I_+(G_a, G_b) = \{p \in G_a \cap G_b \mid \text{sign}_a(p) = \text{sign}_b(p)\}$$
   $$I_-(G_a, G_b) = \{p \in G_a \cap G_b \mid \text{sign}_a(p) = -\text{sign}_b(p)\}$$
   חישוב החיתוכים הישרים וההפוכים מתבצע בסיבוכיות פולינומית מהירה ($O(N_G^2 \cdot |G|)$) ומאתר תוך שניות בודדות חתימות משותפות בכל סדר גודל.

---

### 6. אלגוריתם ה-Greedy Set Cover, חד-ערכיות בדאטה-סט ופונקציית המטרה
כדי לבחור את הסט המינימלי והאיכותי ביותר של חתימות $\text{ES}$, האלגוריתם פותר את בעיית הכיסוי (Set Cover) באופן חמדן איטרטיבי תחת **חד-ערכיות כפולה (Strict 1-to-1)**:
* **לכל היותר וקטור $G$ אחד לכל זוג (דאטה-סט, ES):** חתימת $\text{ES}$ מסוימת לעולם אינה יכולה להופיע פעמיים באותו דאטה-סט/ROI (אם שני וקטורי $G$ באותה דגימה מכילים את החתימה, נבחר רק בעל משקל השונות הגבוה ביותר, והשני נשאר פנוי לייצוג ע"י $\text{ES}$ אחר).
* **כל וקטור $G$ ננעל לחתימת $\text{ES}$ אחת בלבד** וכל חתימת $\text{ES}$ שנבחרת היא ייחודית (0 כפילויות והתאמה מלאה של 1-ל-1 בין `Per_G_Coverage_Detail` לבין `ES_Conflict_Free_Matrix`).
* בכל צעד נבחרת החתימה הממקסמת את הציון המשולב:
$$\text{Score}(\text{ES}) = \left[ \sum_{g \in \text{New}(\text{ES})} w(g) \right] \times \sqrt{|\text{New}(\text{ES})|}$$
* האיבר $\sum w(g)$ מבטיח תעדוף של וקטורי $G$ הנושאים שונות ואנרגיה גבוהה בדאטה-סטים.
* האיבר $\sqrt{|\text{New}(\text{ES})|}$ מבטיח בחירה של חתימות המכסות מספר רב של דאטה-סטים שונים (כאשר $|\text{New}(\text{ES})|$ שווה בדיוק למספר הדאטה-סטים השונים שמתווספים בצעד זה).

---

### 7. בקרת איכות שחזור ($R^2$ ו-$\Delta R^2$)
כדי לוודא שהסט המינימלי של חתימות ה-$\text{ES}$ אינו מאבד מידע ביולוגי חשוב, הפלטפורמה מחשבת לכל דאטה-סט:
1. **$R^2_{\text{full}}$:** איכות השחזור של מטריצת הנתונים $\ln(X)$ תוך שימוש בכל וקטורי ה-$G$ של הדאטה-סט.
2. **$R^2_{\text{optimal}}$:** איכות השחזור תוך שימוש **אך ורק בווקטורי ה-$G$ שכוסו על ידי חתימות ה-$\text{ES}$ שנבחרו**.
3. **אובדן הדחיסה ($\Delta R^2 = R^2_{\text{full}} - R^2_{\text{optimal}}$):** ערך של $\Delta R^2 < 0.05$ מעיד על שחזור באיכות גבוהה מאוד (High Fidelity).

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

### 3. Adaptive Candidate ES Mining (Exact Combinatorics vs Fast Intersection)
- **Auto (Dynamic Load Balancing):** Calculates exact combinatorial workload $\sum_{g} \sum_{k} \binom{|G|}{k}$. If tractable ($\le 1,000,000$ subsets), performs complete exhaustive enumeration. For high-dimensional datasets with thousands of genes, safely transitions to sign-consistent intersection mining in $O(N_G^2 \cdot |G|)$ time to eliminate memory overhead.
- **Force Exact Combinatorial:** Explicitly forces full subset enumeration $\binom{|G|}{k}$ across all G-vectors.
- **Force Fast Intersection Mining:** Explicitly computes direct ($+$) and inverse ($-$) concordant pairwise intersections without combinatorial bottleneck.

### 4. Full-ES Containment, Strict 1-to-1 Per-Dataset Set Cover & R² Verification
An ES of length $k$ matches a G-vector **only via 100% full containment** ($P_{\text{ES}} \subseteq P_G$, zero partial matches and zero sign contradictions). At each greedy step, the solver selects the unique ES maximizing $\text{Score}(\text{ES}) = \left[\sum_{g \in \text{New}(\text{ES})} w(g)\right] \times \sqrt{|\text{New}(\text{ES})|}$ subject to strict bi-directional uniqueness: **at most 1 G-vector per `(Dataset, ES)` pair** (highest variance weight if multiple match) and **at most 1 ES per G-vector**, guaranteeing exact 1-to-1 consistency with `ES_Conflict_Free_Matrix` and quantitative verification via $R^2_{\text{optimal}}$ and $\Delta R^2 = R^2_{\text{full}} - R^2_{\text{optimal}}$.
