/* airquality_kruskal. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data airquality_kruskal;
  do month=5 to 9;
  input n @;
  do i=1 to n;
  input ozone @@;
  output; end; end;
  drop i n;
datalines;
26 41 36 12 18 28 23 19 8 7 16 11 14 18 14 34 6 30 11 1 11 4 32 23 45 115 37
9 29 71 39 23 21 37 20 12 13
26 135 49 32 64 40 77 97 97 85 10 27 7 48 35 61 79 63 16 80 108 20 52 82 50 64 59
26 39 9 16 78 35 66 122 89 110 44 28 65 22 59 23 31 44 21 9 45 168 73 76 118 84 85
29 96 78 73 91 47 32 20 23 21 24 44 21 28 9 13 46 18 13 24 16 13 23 36 7 14 30 14 18 20
;
%start(airquality_kruskal)
%keep(KruskalWallisTest)
proc npar1way data=airquality_kruskal wilcoxon;
  class month;
  var ozone;
run;
%done()
%show
