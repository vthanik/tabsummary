/* camis_paired_shares. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_paired_shares;
  input first $ second $ n @@;
  do i=1 to n;
  person+1;
  output; end;
  drop i n;
datalines;
yes yes 20 yes no 15 no yes 6 no no 5
;
%start(camis_paired_shares)
data _p;
  set camis_paired_shares;
  when=1;
  answer=first;
  output;
  when=2;
  answer=second;
  output;
run;
%keep(CommonPdiff CommonPdiffTests McNemarsTest)
proc freq data=_p;
  tables person*when*answer / commonriskdiff(cl=(mh score newcombe) column=2) noprint;
run;
%done()
%show
