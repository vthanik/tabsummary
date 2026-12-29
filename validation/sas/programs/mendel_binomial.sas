/* mendel_binomial. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data mendel_binomial;
  do kind='event','other';
  input count @@;
  output; end;
datalines;
682 243
;
%start(mendel_binomial)
%keep(BinomialCLs BinomialTest Binomial)
proc freq data=mendel_binomial order=data;
  tables kind / binomial(p=0.75 cl=exact);
  exact binomial;
  weight count;
run;
%done()
%show
