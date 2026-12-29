/* camis_cmh_two. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_cmh_three;
  length age_group $6 group $4 sex $6;
  do age_group='<65','65-80','>80';
  do group='Pbo','High','Low';
  do sex='female','male';
  input count @@;
  output; end; end; end;
datalines;
8 4 4 6 4 3 20 20 25 24 26 19 17 8 5 9 17 12
;
data camis_cmh_two;
  set camis_cmh_three;
  if group ne 'Low' and age_group ne '>80';
run;
%start(camis_cmh_two)
%keep(CMH CommonRelRisks CommonOddsRatios BreslowDayTest PdiffCLs CommonPdiff)
proc freq data=camis_cmh_two order=data;
  tables age_group*group*sex / cmh riskdiff(cl=(wald mn) common);
  weight count;
run;
%done()
%show
