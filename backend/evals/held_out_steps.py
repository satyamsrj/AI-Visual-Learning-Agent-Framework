"""More correct steps, written after the checker was last changed. Same format as true_steps.py."""

RAW = """
exp(-y*f) | -y*exp(-y*f) | differentiate:f | y f
log(1+exp(-y*f)) | -y*sigmoid(-y*f) | differentiate:f | y f
max(0,1-y*f) | relu(1-y*f) | rewrite | y f
a*exp(-b*t) | -a*b*exp(-b*t) | differentiate:t | a b t
x/(1+abs(x)) | 1/(1+abs(x))**2 | differentiate:x | x
x*sigmoid(x) | sigmoid(x)+x*sigmoid(x)*(1-sigmoid(x)) | differentiate:x | x
log((exp(x)+exp(-x))/2) | tanh(x) | differentiate:x | x
1-p**2-(1-p)**2 | 2*p*(1-p) | rewrite | p
2*p*(1-p) | 2-4*p | differentiate:p | p
tp/(tp+(fp+fn)/2) | 2*tp/(2*tp+fp+fn) | rewrite | tp+ fp+ fn+
(1-b)*sum(i,1,t,b**(t-i)) | 1-b**t | rewrite | b t# | 0 < b < 1
a*log(b)-b | a/b-1 | differentiate:b | a b+
(m0/s0+x/s1)/(1/s0+1/s1) | (s1*m0+s0*x)/(s0+s1) | rewrite | m0 x s0+ s1+
1/(1/s0+1/s1) | s0*s1/(s0+s1) | rewrite | s0+ s1+
(m0*s1+x*s0)/(s0+s1) | m0+s0/(s0+s1)*(x-m0) | rewrite | m0 x s0+ s1+
r1+g*(r2+g*v) | r1+g*r2+g**2*v | rewrite | r1 r2 g v
sum(i,0,n-1,g**i*r) | r*(1-g**n)/(1-g) | rewrite | g r n# | 0 < g < 1
q+a*(r+g*v-q) | (1-a)*q+a*(r+g*v) | rewrite | q a r g v
log(1/(1+exp(-z))) | -log(1+exp(-z)) | rewrite | z
x**2*exp(-x) | (2*x-x**2)*exp(-x) | differentiate:x | x
x**2*(y-b*x) | 2*x*y-3*b*x**2 | differentiate:x | x y b
a*x**2+b*x+c | 2*a*x+b | differentiate:x | a b c x
2*a*x+b | -b/(2*a) | solve:x | a+ b x
1/x-l | 1/l | solve:x | x+ l+
x*log(x)-x | log(x) | differentiate:x | x+
log(x) | x*log(x)-x | integrate:x | x+
cos(a*x) | sin(a*x)/a | integrate:x | a+ x
1/x**2 | -1/x | integrate:x | x+
integral(6*x*(1-x),x,0,1) | 1 | rewrite | x
integral(exp(-x),x,0,t) | 1-exp(-t) | rewrite | x t+
sum(i,1,n,i**2) | n*(n+1)*(2*n+1)/6 | rewrite | n#
sin(x)**2+cos(x)**2 | 1 | rewrite | x
exp(m+s**2/2)**2*(exp(s**2)-1) | exp(2*m+2*s**2)-exp(2*m+s**2) | rewrite | m s+
norm(X@w-y)**2/n | 2*transpose(X)@(X@w-y)/n | differentiate:w | X[n,m] w[m] y[n]
(u-v)@(u-v) | 2*(u-v) | differentiate:u | u[n] v[n]
u@transpose(A)@A@u | norm(A@u)**2 | rewrite | A[m,n] u[n]
trace(outer(u,v)) | dot(u,v) | rewrite | u[n] v[n]
(A+outer(u,v))@x | A@x+u*dot(v,x) | rewrite | A[n,n] u[n] v[n] x[n]
inv(A+outer(u,u)) | inv(A)-outer(inv(A)@u,inv(A)@u)/(1+u@inv(A)@u) | rewrite | A[n,n]!spd u[n]
transpose(X)@inv(X@transpose(X)+lam*eye(n)) | inv(transpose(X)@X+lam*eye(m))@transpose(X) | rewrite | X[n,m] lam+
det(c*A) | c**n*det(A) | rewrite | A[n,n] c
det(inv(A)) | 1/det(A) | rewrite | A[n,n]!spd
log(det(A@B)) | log(det(A))+log(det(B)) | rewrite | A[n,n]!spd B[n,n]!spd
trace(A@X@B) | transpose(A)@transpose(B) | differentiate:X | A[k,n] X[n,m] B[m,k]
trace(transpose(W)@S@W) | 2*S@W | differentiate:W | W[n,k] S[n,n]!sym
trace(transpose(X-U@V)@(X-U@V)) | -2*(X-U@V)@transpose(V) | differentiate:U | X[n,m] U[n,k] V[k,m]
x@b-x@A@x/2 | b-A@x | differentiate:x | x[n] b[n] A[n,n]!sym
b-A@x | inv(A)@b | solve:x | x[n] b[n] A[n,n]!spd
norm(dot(a,x)/dot(a,a)*a) | abs(dot(a,x))/norm(a) | rewrite | a[n] x[n]
transpose(X-outer(ones(n),c))@(X-outer(ones(n),c)) | transpose(X)@X-outer(transpose(X)@ones(n),c)-outer(c,transpose(X)@ones(n))+n*outer(c,c) | rewrite | X[n,m] c[m]
(Q@transpose(K)/sqrt(d))@V | Q@transpose(K)@V/sqrt(d) | rewrite | Q[n,k] K[m,k] V[m,p] d+
X@inv(transpose(X)@X)@transpose(X)@X | X | rewrite | X[n,m] | n > m
norm(W@x-y)**2/2 | outer(W@x-y,x) | differentiate:W | W[n,m] x[m] y[n]
dot(y,sigmoid(W@x)) | outer(y*sigmoid(W@x)*(ones(n)-sigmoid(W@x)),x) | differentiate:W | W[n,m] x[m] y[n]
sum(i,1,n,log(1+exp(z[i]))-y[i]*z[i]) | sigmoid(z)-y | differentiate:z | z[n] y[n]
w-e*(b*m+g) | w-e*b*m-e*g | rewrite | w[n] m[n] g[n] e b
"""
