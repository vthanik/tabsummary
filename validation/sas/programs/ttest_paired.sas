/* ttest_paired. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ttest_paired;
  input before after @@;
datalines;
120 128 124 131 130 131 118 127 140 132 128 125 140 141 135 137 126 118 130 132 126 129 127 135
;
%start(ttest_paired)
%keep(Statistics ConfLimits TTests)
proc ttest data=ttest_paired;
  paired before*after;
run;
%done()
%show
