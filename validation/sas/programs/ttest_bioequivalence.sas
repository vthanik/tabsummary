/* ttest_bioequivalence. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ttest_bioequivalence;
  input test reference @@;
datalines;
103.4 90.11 59.92 77.71 68.17 77.71 94.54 97.51 69.48 58.21 72.17 101.3 74.37 79.84 84.44 96.06 96.74 89.30 94.26 97.22 48.52 61.62 95.68 85.80
;
%start(ttest_bioequivalence)
%keep(Statistics ConfLimits EquivLimits EquivTests TTests)
proc ttest data=ttest_bioequivalence dist=lognormal tost(0.8,1.25);
  paired test*reference;
run;
%done()
%show
