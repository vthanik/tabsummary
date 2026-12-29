/* depression_signed_rank. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data depression_signed_rank;
  input before after @@;
  d=before-after;
datalines;
1.83 0.878 0.5 0.647 1.62 0.598 2.48 2.05 1.68 1.06 1.88 1.29 1.55 1.06 3.06 3.14 1.3 1.29
;
%start(depression_signed_rank)
%keep(TestsForLocation)
proc univariate data=depression_signed_rank;
  var d;
run;
%done()
%show
