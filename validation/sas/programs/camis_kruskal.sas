/* camis_kruskal. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_kruskal;
  length group $10;
  do group='setosa','versicolor','virginica';
  do i=1 to 6;
  input value @@;
  output; end; end;
  drop i;
datalines;
3.4 3.0 3.4 3.2 3.5 3.1 2.7 2.9 2.7 2.6 2.5 2.5 3.0 3.0 3.1 3.8 2.7 3.3
;
%start(camis_kruskal)
%keep(WilcoxonScores KruskalWallisTest)
proc npar1way data=camis_kruskal wilcoxon;
  class group;
  var value;
run;
%done()
%show
