/* camis_one_share. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_one_share;
  do answer='yes','no';
  input count @@;
  output; end;
datalines;
36 118
;
%start(camis_one_share)
%keep(Binomial BinomialEst BinomialCLs BinomialTest)
proc freq data=camis_one_share order=data;
  tables answer / binomial(level='yes' cl=(ac blaker cp jeffreys lr logit midp wald wilson));
  weight count;
run;
%done()
%keep(BinomialCLs)
proc freq data=camis_one_share order=data;
  tables answer / binomial(level='yes' cl=(wald(correct) wilson(correct)));
  weight count;
run;
%done(corrected)
%show
