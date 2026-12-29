/* camis_jonckheere_stay. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_jonckheere_stay;
  do group=1 to 3;
  do i=1 to ifn(group=2,5,6);
  input value @@;
  output; end; end;
  drop i;
datalines;
7 1 2 6 11 8 4 7 16 11 21 20 25 13 9 14 11
;
%start(camis_jonckheere_stay)
%keep(JTTest)
proc freq data=camis_jonckheere_stay;
  tables group*value / jt;
run;
%done()
%show
