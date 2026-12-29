/* mixed_heights. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data mixed_heights;
  input family gender $ height @@;
datalines;
1 F 67 1 F 66 1 F 64 1 M 71 1 M 72 2 F 63 2 F 63 2 F 67 2 M 69 2 M 68 2 M 70 3 F 63 3 M 64 4 F 67 4 F 66 4 M 67 4 M 67 4 M 69
;
%start(mixed_heights)
%keep(CovParms Tests3)
proc mixed data=mixed_heights;
  class family gender;
  model height=gender family family*gender;
run;
%done()
%show
