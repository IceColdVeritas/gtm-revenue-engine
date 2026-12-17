# Building the Data Studio report, step by step

For the owner, once per report. It takes about 60–90 minutes. Data Studio was called Looker Studio
until Google renamed it, and some menu names may differ slightly from what you see. Where a
menu differs, look for the same word nearby. Every file mentioned is in
the repository's `dashboard/data/` folder (on the owner's Mac,
`~/Documents/claude-ds/gtm-revenue-engine/dashboard/data/`).

## Phase 1: the Google Sheet (about 10 minutes)

1. Open sheets.new in the browser where your Google account is signed in. A blank Sheet opens.
2. Click its title, "Untitled spreadsheet", and type `Tallywick revenue engine`.
3. Import the first CSV: File → Import → Upload → Browse, and pick `funnel.csv`. In the dialog:
   - Import location: **Insert new sheet(s)**.
   - Separator type: **Detect automatically**.
   - **Untick** "Convert text to numbers, dates and formulas". Otherwise the Sheet turns
     `2025-01` into a date while `all` stays text, which breaks the report's filters.
   - Click **Import data**.
4. Repeat step 3 for `handoffs.csv`, `arr_bridge.csv`, `renewal_timing.csv` and
   `activation_risk.csv`. Each becomes its own tab.
5. Rename each tab to its file name without `.csv`, if it is not named so already: right-click
   the tab → Rename.
6. Delete the empty first tab "Sheet1": right-click → Delete.
7. Check: the tab `funnel` has 4,601 rows (1 header and 4,600 data rows), and `arr_bridge` has 25.

## Phase 2: connect the report to the Sheet (about 15 minutes)

1. Open datastudio.google.com (lookerstudio.google.com leads to the same place). Click
   **Create → Report**. The first time, Google asks you to accept its terms and set a country.
   That is your decision (`AGENTS.md`: the owner accepts terms).
2. A dialog "Add data to report" opens. Choose **Google Sheets**, then the spreadsheet
   `Tallywick revenue engine`, then the worksheet `funnel`. Keep "Use first row as headers"
   ticked, then click **Add → Add to report**.
3. Add the other four tabs the same way: menu **Resource → Manage added data sources → Add a
   data source → Google Sheets**, once each for `handoffs`, `arr_bridge`, `renewal_timing` and
   `activation_risk`.
4. Set the field types. Because the import kept everything as text, numbers must be marked as
   numbers. In **Resource → Manage added data sources**, click **Edit** next to each source; in
   the field list, change the "Type" column as follows, then click **Done**:
   - `funnel`: Number for `entered`, `converted`, `median_days`, `p90_days`, `mature`; Percent
     for `conversion_rate`; Currency (USD) for `open_arr`, `won_arr`, `lost_arr`.
   - `handoffs`: Number for `population`, `met`, `median_delay_days`, `p90_delay_days`,
     `sla_days`, `sla_breach`, `mature`; Percent for `met_share`.
   - `arr_bridge`: Currency (USD) for every `…_arr` column; Percent for `nrr`, `grr`; Number for
     `path1_signals`, `path2_signals`. Leave `month` as Text: it sorts correctly as `YYYY-MM`.
   - `renewal_timing`: Number for `renewals_due`, `opened`, `opened_90`, `opened_60`,
     `opened_30`, `median_days_before_end`, `mature`; Percent for `share_90`, `share_60`,
     `share_30`.
   - `activation_risk`: Currency (USD) for `current_arr`; Number for `still_not_activated`.
5. In the same edit screen, keep **Data credentials: Owner's credentials** (the default). This
   lets viewers with the link see the data without access to your Sheet.
6. Name the report: click "Untitled Report" at the top left and type `Tallywick revenue engine`.

How filters work below: select a chart, then in the panel on the right open **Setup → Filter →
Add a filter**. Name the filter, choose **Include**, the field, the condition **Equal to (=)**
and the value. A second line is added with **AND**. A filter you made once can be reused on
other charts of the same source.

## Phase 3: the six pages (about 45 minutes)

Add pages with **Page → New page** and rename them in **Page → Manage pages**. Put them in this
order.

### Page 1: Risk (source `activation_risk`)

1. **Insert → Scorecard.** Metric: **Record Count**. In Style, set the label to "Accounts won,
   not activated".
2. **Insert → Scorecard.** Metric: `current_arr` (Sum). Label: "Their current ARR".
3. **Insert → Table.** Dimensions: `account_id`, `segment`, `channel`, `region`, `term_start`.
   Metric: `current_arr`. Sort: `current_arr`, Descending. Filter: `still_not_activated`
   Equal to `1`. Add the title (Insert → Text): "Still not activated".
4. Expected figures: 526 accounts and $4,336,483.

### Page 2: Funnel (source `funnel`)

1. **Add a control → Drop-down list.** Control field: `dimension`. Default selection: `all`.
   Single select: on (in Style or Setup, depending on the version).
2. **Insert → Table.** Dimensions: `step`, `dimension_value`. Metrics: `entered`, `converted`,
   `conversion_rate`, `median_days`, `p90_days`, `won_arr`. Sort: `step` Ascending. Filter:
   `cohort_month` Equal to `all`.
3. **Insert → Bar chart.** Dimension: `step`. Metric: `conversion_rate`. Filter: `cohort_month`
   = `all` AND `dimension` = `all`. Sort: `step` Ascending.
4. Check: with the control on `all`, C1 shows 12,292 entered and 64.64 %.

### Page 3: Hand-offs (source `handoffs`)

1. **Insert → Table.** Dimensions: `sla`, `dimension_value`. Metrics: `population`, `met_share`,
   `median_delay_days`, `sla_days`, `sla_breach`. Filters: `cohort_month` = `all` AND
   `dimension` = `segment_region`. Sort: `sla` Ascending.
2. Colour the breaches: with the table selected, Style → **Conditional formatting → Add**. Rule:
   `sla_breach` Equal to `1`, background red, applied to the whole row.
3. Add a text box: "An empty median means more than half of the group had no touch at all
   (counted as infinitely late)."
4. Check: H1 `mid_market|emea` is red, with met share 10.11 % and median 4.

### Page 4: Trial → paid (source `funnel`)

1. **Insert → Bar chart.** Dimension: `dimension_value`. Metric: `conversion_rate`. Filters:
   `step` = `TP` AND `cohort_month` = `all` AND `dimension` = `channel`; plus, to hide the
   channels without trials, `entered` **Greater than (>)** `0`. Sort: `conversion_rate`
   Ascending.
2. **Insert → Table** next to it. Dimension: `dimension_value`. Metrics: `entered`, `converted`,
   `conversion_rate`. Same filters.
3. **Insert → Pivot table** below. Row dimension: `dimension_value`. Column dimension: `step`.
   Metric: `conversion_rate`. Filters: `cohort_month` = `all` AND `dimension` = `channel` AND
   `step` **In** `C1, C3`. This shows steps C1 and C3 by channel, where the trials drop out.
4. Check: paid_social 13.23 % on 2,207 sign-ups; the others 39–42 %.

### Page 5: ARR bridge (source `arr_bridge`)

1. **Insert → Combo chart.** Dimension: `month`, sorted Ascending. Metrics: `new_arr`,
   `expansion_arr`, `contraction_arr`, `churn_arr` as bars, and `end_arr` as a line. In
   Style, set series 5 to "Line" and to the right axis.
2. **Insert → Table** below. Dimension: `month`. Metrics: `start_arr`, `new_arr`,
   `new_path1_arr`, `expansion_path1_arr`, `expansion_path2_arr`, `contraction_arr`,
   `churn_arr`, `end_arr`, `nrr`, `grr`. Sort: `month` Ascending. Rows per page: 25.
3. Check: the last month, 2026-11, ends at $26,819,647.

### Page 6: Renewal timing (source `renewal_timing`)

1. **Insert → Table.** Dimension: `dimension_value`. Metrics: `renewals_due`, `opened`,
   `share_90`, `share_60`, `share_30`, `median_days_before_end`. Filters: `cohort_month` = `all`
   AND `dimension` = `segment`.
2. **Insert → Bar chart.** Dimension: `cohort_month`. Metrics: `share_90`, `share_60`,
   `share_30`. Filters: `dimension` = `all` AND `mature` = `1` AND `cohort_month` Not equal
   to `all` (choose **Exclude** for that line).

## Phase 4: share and hand over (about 10 minutes)

1. Click **View** (top right) and walk through the six pages. Compare them with the list in
   the root `README.md`, "What the dashboard shows".
2. Click **Share → Manage access**. Under link settings, choose **Anyone on the internet with
   the link can view**, then click **Copy link**.
3. Take the screenshot: open page 3 or 4 in View mode, press Cmd+Shift+4 and drag over the
   charts. The Mac saves the file on the Desktop.
4. Send the agent the link and the screenshot's path, plus the demo video's link once it is
   recorded. The agent fills in the README and the release line.

After the repository goes public, each tab can switch from the upload to a live import
(`dashboard/README.md`, step 3). Each tab then refreshes by itself after a push.
