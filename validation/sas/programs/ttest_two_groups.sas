/* ttest_two_groups. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ttest_two_groups;
  do group='f','m';
  do i=1 to 7;
  input score @@;
  output; end; end;
  drop i;
datalines;
75 76 80 77 80 77 73 82 80 85 85 78 87 82
;
%start(ttest_two_groups)
%keep(Statistics ConfLimits TTests Equality)
proc ttest data=ttest_two_groups cochran ci=equal;
  class group;
  var score;
run;
%done()
%show
