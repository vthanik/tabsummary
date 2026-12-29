/* ttest_graze. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ttest_graze;
  do group='continuous','controlled';
  do i=1 to 16;
  input gain @@;
  output; end; end;
  drop i;
datalines;
94 12 26 89 88 96 85 130 75 54 112 69 104 95 53 21
45 62 96 128 120 99 28 50 109 115 39 96 87 100 76 80
;
%start(ttest_graze)
%keep(Statistics ConfLimits TTests Equality)
proc ttest data=ttest_graze;
  class group;
  var gain;
run;
%done()
%show
