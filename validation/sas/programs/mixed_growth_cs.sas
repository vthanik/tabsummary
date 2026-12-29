/* mixed_growth_cs. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data mixed_growth_un;
  input gender $ y1-y4 @@;
  person=_n_;
  array v y1-y4;
  do age=8 to 14 by 2;
  y=v((age-6)/2);
  s=age;
  output; end;
  drop y1-y4;
datalines;
F 21 20 21.5 23 F 21 21.5 24 25.5 F 20.5 24 24.5 26 F 23.5 24.5 25 26.5 F 21.5 23 22.5 23.5 F 20 21 21 22.5 F 21.5 22.5 23 25 F 23 23 23.5 24 F 20 21 22 21.5 F 16.5 19 19 19.5 F 24.5 25 28 28
M 26 25 29 31 M 21.5 22.5 23 26.5 M 23 22.5 24 27.5 M 25.5 27.5 26.5 27 M 20 23.5 22.5 26 M 24.5 25.5 27 28.5 M 22 22 24.5 26.5 M 24 21.5 24.5 25.5 M 23 20.5 31 26 M 27.5 28 31 31.5 M 23 23 23.5 25 M 21.5 23.5 24 28 M 17 24.5 26 29.5 M 22.5 25.5 25.5 26 M 23 24.5 26 30 M 22 21.5 23.5 25
;
%start(mixed_growth_cs,data=mixed_growth_un)
%keep(CovParms FitStatistics SolutionF Tests3)
proc mixed data=mixed_growth_un method=ml;
  class person gender s;
  model y=gender age gender*age / solution;
  repeated s / subject=person type=cs;
run;
%done()
%keep(CovParms FitStatistics SolutionF Tests3)
proc mixed data=mixed_growth_un method=ml convh=1e-12 maxiter=100;
  class person gender s;
  model y=gender age gender*age / solution;
  repeated s / subject=person type=cs;
run;
%done(tight)
%show
