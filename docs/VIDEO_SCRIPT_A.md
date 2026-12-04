# AgriSense DS2 · Co-narrated demo script

Target runtime **3:35**. Shot directions are off mic. Start with O11.1 selected.

## 0:00–0:35 · Mobile

**Shot.** Open `/mobile` with the demo clock and peach parcel card visible. Show the verdict and switch to Greek.

**A, opening line (0:00–0:10).** “Our observation clock is 15 July 2025 at 2 a.m. in Athens. This is real AgroNIT data from Thessaly.”

**B.** “The grower opens the peach parcel and sees ‘Check sensor’. The card puts the recommended action beside the readings and is available in English and Greek.”

## 0:35–1:25 · X-Ray raw vs. cleaned

**Shot.** Open `/`. Toggle Raw and Cleaned on O11.1 and open the air-gap evidence fact.

**A.** “The raw data says ‘Water’. Probe 24 was at its dry ceiling for 99.4 percent of 7,393 hourly readings from April first, 2024 onward. That period includes 11 irrigations totalling 784.2 millimetres. The probe barely responded. Our quality checks flag that pattern and change the verdict to ‘Check sensor’. Here’s the evidence behind the decision.”

**Shot.** Hold on the raw and cleaned verdicts and show an assumption label. The history figures describe the probe audit. The X-Ray shows the bundled demo window.

## 1:25–2:25 · Ask in English and Greek

**Shot.** Submit “What’s wrong with O11.1?” in English. Open a cited fact. Switch to Greek and submit “Τι συμβαίνει στο αγροτεμάχιο O11.1;”.

**B.** “I can ask about the same parcel in English or Greek. The answer comes from the same deterministic parcel diagnostics, and I can open the evidence it cites. Gemini can choose the tool. With no key, the app routes the question itself.”

**B.** “Ask passed 24 out of 24 evaluation questions both with Gemini enabled and in deterministic mode. With Gemini enabled, the 95th-percentile response time was about three quarters of a second.”

## 2:25–3:00 · Verify Live

**Shot.** Click **Verify Live**, allow time for the response, and show the matched overlap, QC agreement and `DS2-LIVE` badge after success.

**A, after success.** “We just called the AgroNIT DS2 API. All 229 overlapping readings match the snapshot, and the quality flags agree.”

**Recording contingency.** If the call fails, show the reported status and describe 229/229 and flag agreement as the result of the earlier verified run.

## 3:00–3:35 · Closing

**Shot.** Return to the O11.1 verdict with X-Ray evidence visible. Show the `obs_long` Parquet download.

**A.** “The feed provides hourly averages. We use gaps in those readings to detect outages, and packet-level confirmation would require uplink IDs. The cleaned data and its quality flags are available as Parquet.”

**B.** “On this peach parcel, the next step is to check the probe before scheduling more water.”
