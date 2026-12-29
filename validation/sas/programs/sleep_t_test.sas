/* sleep_t_test. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data sleep_t_test;
  do group=1,2;
  do person=1 to 10;
  input extra @@;
  output; end; end;
datalines;
0.7 -1.6 -0.2 -1.2 -0.1 3.4 3.7 0.8 0 2 1.9 0.8 1.1 0.1 -0.1 4.4 5.5 1.6 4.6 3.4
;
%start(sleep_t_test)
%keep(TTests ConfLimits)
proc ttest data=sleep_t_test;
  class group;
  var extra;
run;
%done()
proc transpose data=sleep_t_test out=_p prefix=g;
  by group;
  var extra;
run;
data _p;
  merge sleep_t_test(where=(group=1) rename=(extra=g1)) sleep_t_test(where=(group=2) rename=(extra=g2));
  by person;
run;
%keep(TTests ConfLimits)
proc ttest data=_p;
  paired g1*g2;
run;
%done(paired)
%show
