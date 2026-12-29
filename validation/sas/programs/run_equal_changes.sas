/* run_equal_changes. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_equal_changes;
  do pair=1 to 25;
  x=3.3+pair;
  y=3+pair;
  same=1;
  g=1+(pair>12);
  z=ifn(g=1,mod(pair,5),2*mod(pair,7));
  output; end;
run;
%start(run_equal_changes)
%keep(TTests Statistics)
proc ttest data=run_equal_changes;
  paired x*y;
run;
%done()
data _e;
  set run_equal_changes;
  d=x-y;
  e=1;
run;
%keep(TestsForLocation)
proc univariate data=_e;
  var e;
run;
%done(all one)
%keep(TestsForLocation)
proc univariate data=_e;
  var d;
run;
%done(changes)
%keep(Equality)
proc ttest data=run_equal_changes;
  class g;
  var z;
run;
%done(folded)
%show
