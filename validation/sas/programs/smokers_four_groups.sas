/* smokers_four_groups. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data smokers_four_groups;
  do group=1 to 4;
  do smoker=1,0;
  input count @@;
  output; end; end;
datalines;
83 3 90 3 129 7 70 12
;
%start(smokers_four_groups)
%keep(ChiSq TrendTest)
proc freq data=smokers_four_groups;
  tables group*smoker / chisq trend;
  weight count;
run;
%done()
%keep(TrendTest)
proc freq data=smokers_four_groups;
  weight count;
  tables group*smoker / trend;
run;
%done(trend)
%show
