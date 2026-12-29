/* insect_sprays. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data insect_sprays;
  do spray='A','B','C','D','E','F';
  do i=1 to 12;
  input count @@;
  output; end; end;
  drop i;
datalines;
10 7 20 14 14 12 10 23 17 20 14 13 11 17 21 11 16 14 17 17 19 21 7 13 0 1 7 2 3 1 2 1 3 0 1 4 3 5 12 6 4 3 5 5 5 5 2 4 3 5 3 5 3 6 1 1 3 2 6 4 11 9 15 22 15 16 13 10 26 26 24 13
;
%start(insect_sprays)
%keep(HOVFTest)
proc glm data=insect_sprays;
  class spray;
  model count=spray;
  means spray / hovtest=levene(type=square);
run;
quit;
%done(levene)
%keep(HOVFTest)
proc glm data=insect_sprays;
  class spray;
  model count=spray;
  means spray / hovtest=levene(type=abs);
run;
quit;
%done(levene absolute)
%keep(HOVFTest)
proc glm data=insect_sprays;
  class spray;
  model count=spray;
  means spray / hovtest=bf;
run;
quit;
%done(brown forsythe)
%keep(Bartlett Welch OverallANOVA)
proc glm data=insect_sprays;
  class spray;
  model count=spray;
  means spray / hovtest=bartlett welch;
run;
quit;
%done()
%keep(KruskalWallisTest)
proc npar1way data=insect_sprays wilcoxon;
  class spray;
  var count;
run;
%done()
%show
