# OutcomeIQ Attainment Formulas (R Engine Specification)

All official attainment calculations execute inside [attainment_engine.R](file:///c:/Users/adity/OneDrive/Desktop/Nexa/OutcomeIQ/r-engine/attainment/attainment_engine.R). Thresholds, assessment weights, and absent policies are configurable via `attainment_policies` by an Administrator and are **not fixed NBA mandates**.

## 1. Course Outcome (CO) Attainment

### Step 1: Individual Student CO Score Percentage
For each student and each CO within an assessment bucket (Internal vs External):

$$\text{Student CO Score \%} = \frac{\sum_{q \in Q_{CO}} (\text{marks}_{q} \times w_{q})}{\sum_{q \in Q_{CO}} (\text{max\_marks}_{q} \times w_{q})} \times 100$$

- Multi-CO questions split marks using documented allocation weights $w_q$ summing to $1.0$.
- Blank/unattempted values (`NA`) are excluded; explicit `0` marks are retained.
- Absent students follow the assessment's `absent_policy` (`exclude` removes from eligible denominator; `zero` scores as `0`).

### Step 2: Bucket Attainment Percentage

$$\text{CO Attainment \%} = \frac{\text{Eligible Students Scoring} \ge \text{Score Threshold}}{\text{Total Eligible Students Assessed}} \times 100$$

**Worked Verification Case (Tested in `test-attainment.R`):**
- Eligible Students = `60`
- Score Threshold = `60%`
- Students Meeting Threshold = `45`
- $\text{CO Attainment} = \frac{45}{60} \times 100 = \mathbf{75\%}$

### Step 3: Attainment Level Mapping (Editable Demo Policy)
- **Level 3:** Attainment $\ge 70\%$
- **Level 2:** $60\% \le \text{Attainment} < 70\%$
- **Level 1:** $50\% \le \text{Attainment} < 60\%$
- **Level 0:** Attainment $< 50\%$

Under this demo policy, $75\% \rightarrow \textbf{Level 3}$.

### Step 4: Direct Attainment

$$\text{Direct Attainment} = \frac{W_{int} \times \text{Internal \%} + W_{ext} \times \text{External \%}}{W_{int} + W_{ext}}$$

Default demo weights: $W_{int} = 30\%$, $W_{ext} = 70\%$. If one bucket has no assessed marks, the available bucket is used and a missing-data warning is logged.

### Step 5 & 6: Indirect Survey & Final CO Attainment
Course exit survey ratings (e.g. 1–5 scale) are normalized to $0\text{--}100\%$:

$$\text{Final CO Attainment} = \frac{W_{dir} \times \text{Direct \%} + W_{ind} \times \text{Indirect \%}}{W_{dir} + W_{ind}}$$

Default weights: $W_{dir} = 80\%$, $W_{ind} = 20\%$. If indirect survey data is unavailable:
- Under `direct_only` policy: Final = Direct (status tagged `direct_only`, never silently counted as 0).
- Under `incomplete` policy: Final = `N/A` (status tagged `insufficient_data`).

---

## 2. Program Outcome (PO) & PSO Attainment

Only **HOD-approved** CO-PO and CO-PSO mappings are eligible. Zero strengths (`0`) are ignored.

$$\text{PO}_j \text{ Attainment} = \frac{\sum_{i} (\text{CO}_i \text{ Final \%} \times S_{i,j})}{\sum_{i} S_{i,j}}, \quad S_{i,j} \in \{1, 2, 3\}$$

**Worked Verification Case (Tested in `test-attainment.R`):**
- $\text{CO1} = 80\%$ with strength $3$; $\text{CO2} = 70\%$ with strength $2$
- $\text{PO1} = \frac{80 \times 3 + 70 \times 2}{3 + 2} = \frac{240 + 140}{5} = \mathbf{76\%}$
- If no mapped CO has positive strength, returns **`N/A`**.

### Department-Level PO/PSO Aggregation
Across multiple courses $k$ in a department:
- `equal`: arithmetic mean of course-level PO attainment across contributing courses.
- `credit_weighted`: weighted mean using `course.credits`.
