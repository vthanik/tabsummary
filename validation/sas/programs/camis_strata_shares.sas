/* camis_strata_shares. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_strata_shares;
  length age_group $6 group $7 answer $3;
  do age_group='<65','65-80','>80';
  do group='active','placebo';
  input yes n @@;
  answer='yes';
  count=yes;
  output;
  answer='no';
  count=n-yes;
  output; end; end;
  drop yes n;
datalines;
4 17 1 12 21 94 5 40 11 43 6 25
;
%start(camis_strata_shares)
%keep(CommonPdiff CommonPdiffTests)
proc freq data=camis_strata_shares order=data;
  tables age_group*group*answer / commonriskdiff(cl=(mh score newcombe mr) test=(mh score mr)) noprint;
  weight count;
run;
%done()
%show
