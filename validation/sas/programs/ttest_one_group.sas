/* ttest_one_group. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ttest_one_group;
  input time @@;
datalines;
43 90 84 87 116 95 86 99 93 92 121 71 66 98 79 102 60 112 105 98
;
%start(ttest_one_group)
%keep(Statistics ConfLimits TTests)
proc ttest data=ttest_one_group h0=80 sides=u alpha=0.1;
  var time;
run;
%done()
%show
