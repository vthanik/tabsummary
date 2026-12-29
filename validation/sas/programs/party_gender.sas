/* party_gender. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data party_gender;
  do gender='A','B';
  do party='A','B','C';
  input count @@;
  output; end; end;
datalines;
762 327 468 484 239 477
;
%start(party_gender)
%keep(ChiSq)
proc freq data=party_gender;
  tables gender*party / chisq;
  weight count;
run;
%done()
%show
