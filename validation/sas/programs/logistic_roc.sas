/* logistic_roc. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data logistic_roc;
  input albumin protein score outcome @@;
datalines;
3.0 5.8 0 0 3.2 6.3 5 1 3.9 6.8 7 1 2.8 4.8 4 0 3.2 5.8 7 1 0.9 4.0 5 0 2.5 5.7 2 0 1.6 5.6 5 1 3.8 5.7 5 1 3.7 6.7 4 1 3.2 5.4 6 1 3.8 6.6 4 1 4.1 6.6 5 1 3.6 5.7 5 1 4.3 7.0 6 1
3.6 6.7 6 0 2.3 4.4 4 1 4.2 7.6 6 0 4.0 6.6 4 0 3.5 5.8 4 1 3.8 6.8 3 1 3.0 4.7 2 0 4.5 7.4 5 1 3.7 7.4 5 1 3.1 6.6 4 1 4.1 8.2 4 1 4.3 7.0 5 1 4.3 6.5 6 1 3.2 5.1 5 1 2.6 4.7 4 1
3.3 6.8 4 0 1.7 4.0 3 0 3.7 6.1 5 1 3.3 6.3 3 1 4.2 7.7 4 1 3.5 6.2 5 1 2.9 5.7 1 0 2.1 4.8 3 1 2.8 6.2 2 0 4.0 7.0 3 1 3.3 5.7 4 1 3.7 6.9 5 1 3.6 6.6 5 1
;
%start(logistic_roc)
%keep(ROCAssociation ROCContrastEstimate ParameterEstimates)
proc logistic data=logistic_roc;
  model outcome(event='0')=albumin protein score / nofit ;
  roc 'albumin' albumin;
  roc 'score' score;
  roc 'protein' protein;
  roccontrast reference('score') / estimate e;
run;
%done()
%keep(ROCAssociation ROCContrastEstimate ParameterEstimates)
proc logistic data=logistic_roc;
  model outcome(event='0')=albumin protein score / nofit gconv=1e-20 xconv=1e-13 maxiter=60;
  roc 'albumin' albumin;
  roc 'score' score;
  roc 'protein' protein;
  roccontrast reference('score') / estimate e;
run;
%done(tight)
%show
