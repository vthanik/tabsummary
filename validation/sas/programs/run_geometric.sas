/* run_geometric. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_geometric;
  input id period product $ auc @@;
datalines;
1 1 T 101 1 2 R 110 2 1 R 88 2 2 T 95 3 1 T 140 3 2 R 128 4 1 R 60 4 2 T 71 5 1 T 99 5 2 R 105 6 1 R 120 6 2 T 117 7 1 T 77 7 2 R 80 8 1 R 132 8 2 T 150 9 1 T 94 9 2 R 90 10 1 T 105 10 2 R 99
;
%start(run_geometric)
%keep(Statistics ConfLimits TTests Equality)
proc ttest data=run_geometric dist=lognormal test=ratio;
  class product;
  var auc;
run;
%done()
%keep(Statistics ConfLimits TTests)
proc ttest data=run_geometric dist=lognormal h0=100;
  var auc;
run;
%done(one group)
proc sort data=run_geometric out=_g;
  by id;
run;
proc transpose data=_g out=_w;
  by id;
  id product;
  var auc;
run;
%keep(Statistics ConfLimits TTests)
proc ttest data=_w dist=lognormal test=ratio;
  paired T*R;
run;
%done(paired)
%show
