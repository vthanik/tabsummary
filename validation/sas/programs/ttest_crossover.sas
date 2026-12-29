/* ttest_crossover. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ttest_crossover;
  input first $ second $ period1 period2 @@;
datalines;
for sal 310 270 for sal 310 260 for sal 370 300 for sal 410 390 for sal 250 210 for sal 380 350 for sal 330 365
sal for 370 385 sal for 310 400 sal for 380 410 sal for 290 320 sal for 260 340 sal for 90 220
;
%start(ttest_crossover)
%keep(Statistics ConfLimits TTests Equality)
proc ttest data=ttest_crossover;
  var period1 period2 / crossover=(first second);
run;
%done()
%show
