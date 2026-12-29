/* camis_jonckheere_dose. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_jonckheere_dose;
  do group=0,20,60,180;
  do i=1 to ifn(group in (60),6,6);
  input value @@;
  output; end; end;
  drop i;
datalines;
27 28 27 31 34 32 31 35 34 32 31 33 32 33 30 34 37 36 40 39 41 38 42 43
;
%start(camis_jonckheere_dose)
%keep(JTTest)
proc freq data=camis_jonckheere_dose;
  tables group*value / jt;
run;
%done()
%show
