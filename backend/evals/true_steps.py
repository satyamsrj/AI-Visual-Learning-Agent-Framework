"""Correct steps from standard ML and calculus textbooks, written by hand.

Format: before | after | operation[:variable] | symbols | conditions
Symbols: name (real), name+ (positive), name# (integer), name[n,m] (shape), name!spd, name!sym, name!orth
"""

from app.models import Step, Symbol

RAW = """
(w*x-y)**2 | 2*x*(w*x-y) | differentiate:w | w x y
(w*x+b-y)**2 | 2*(w*x+b-y) | differentiate:b | w x y b
(a-b)**2 | a**2-2*a*b+b**2 | rewrite | a b
a**2-b**2 | (a-b)*(a+b) | rewrite | a b
a*x**2+b*x+c | a*(x+b/(2*a))**2+c-b**2/(4*a) | rewrite | a+ b c x
1/(1+exp(-z)) | exp(z)/(1+exp(z)) | rewrite | z
1/(1+exp(-z)) | exp(-z)/(1+exp(-z))**2 | differentiate:z | z
sigmoid(z) | sigmoid(z)*(1-sigmoid(z)) | differentiate:z | z
1-sigmoid(z) | sigmoid(-z) | rewrite | z
log(sigmoid(z)) | 1-sigmoid(z) | differentiate:z | z
log(1+exp(z)) | sigmoid(z) | differentiate:z | z
-y*log(sigmoid(z))-(1-y)*log(1-sigmoid(z)) | sigmoid(z)-y | differentiate:z | y z
-y*log(p)-(1-y)*log(1-p) | -y/p+(1-y)/(1-p) | differentiate:p | y p | 0 < p < 1
-y/p+(1-y)/(1-p) | (p-y)/(p*(1-p)) | rewrite | y p | 0 < p < 1
log(p/(1-p)) | log(p)-log(1-p) | rewrite | p | 0 < p < 1
log(p/(1-p)) | 1/(p*(1-p)) | differentiate:p | p | 0 < p < 1
tanh(z) | 1-tanh(z)**2 | differentiate:z | z
tanh(z) | (exp(z)-exp(-z))/(exp(z)+exp(-z)) | rewrite | z
tanh(z) | 2*sigmoid(2*z)-1 | rewrite | z
exp(-(x-mu)**2/(2*s**2)) | -(x-mu)/s**2*exp(-(x-mu)**2/(2*s**2)) | differentiate:x | x mu s+
log(exp(-(x-mu)**2/(2*s**2))/(s*sqrt(2*pi))) | -(x-mu)**2/(2*s**2)-log(s)-log(2*pi)/2 | rewrite | x mu s+
-(x-mu)**2/(2*s**2)-log(s) | (x-mu)/s**2 | differentiate:mu | x mu s+
-(x-mu)**2/(2*s**2)-log(s) | (x-mu)**2/s**3-1/s | differentiate:s | x mu s+
log(s2/s1)+(s1**2+(m1-m2)**2)/(2*s2**2)-1/2 | (m1-m2)/s2**2 | differentiate:m1 | s1+ s2+ m1 m2
log(s2/s1)+(s1**2+(m1-m2)**2)/(2*s2**2)-1/2 | -1/s1+s1/s2**2 | differentiate:s1 | s1+ s2+ m1 m2
-log(s)+(s**2+m**2-1)/2 | m | differentiate:m | s+ m
k*log(p)+(n-k)*log(1-p) | k/p-(n-k)/(1-p) | differentiate:p | n# k# p | 0 < p < 1
k/p-(n-k)/(1-p) | k/n | solve:p | n# k#  p | 0 < p < 1
k*log(r)-r | k/r-1 | differentiate:r | k# r+
n/r-t | n/t | solve:r | n# r+ t+
2*x*(w*x-y) | y/x | solve:w | w x+ y
2*x*(w*x-y)+2*lam*w | x*y/(x**2+lam) | solve:w | w x y lam+
(w*x-y)**2+lam*w**2 | 2*x*(w*x-y)+2*lam*w | differentiate:w | w x y lam+
w-eta*(2*x*(w*x-y)) | (1-2*eta*x**2)*w+2*eta*x*y | rewrite | w eta x y
b*m+(1-b)*g | m+(1-b)*(g-m) | rewrite | b m g
exp(a+b) | exp(a)*exp(b) | rewrite | a b
log(a*b) | log(a)+log(b) | rewrite | a+ b+
log(a/b) | log(a)-log(b) | rewrite | a+ b+
log(a**b) | b*log(a) | rewrite | a+ b
exp(a)/(exp(a)+exp(b)) | sigmoid(a-b) | rewrite | a b
log(exp(a)+exp(b)) | a+log(1+exp(b-a)) | rewrite | a b
log(exp(a)+exp(b)) | exp(a)/(exp(a)+exp(b)) | differentiate:a | a b
exp(a)/(exp(a)+exp(b)) | exp(a)*exp(b)/(exp(a)+exp(b))**2 | differentiate:a | a b
-p*log(p)-(1-p)*log(1-p) | log((1-p)/p) | differentiate:p | p | 0 < p < 1
p*log(p/q)+(1-p)*log((1-p)/(1-q)) | (q-p)/(q*(1-q)) | differentiate:q | p q | 0 < p < 1 ; 0 < q < 1
2*p*r/(p+r) | 2/(1/p+1/r) | rewrite | p+ r+
x*exp(-l*x) | (1-l*x)*exp(-l*x) | differentiate:x | x l+
l*exp(-l*x) | -exp(-l*x) | integrate:x | x l+
1/(1+x**2) | -2*x/(1+x**2)**2 | differentiate:x | x
sqrt(x**2+e**2) | x/sqrt(x**2+e**2) | differentiate:x | x e+
sin(a*x) | a*cos(a*x) | differentiate:x | a x
x**n | n*x**(n-1) | differentiate:x | x+ n#
sum(i,1,n,i) | n*(n+1)/2 | rewrite | n#
sum(i,0,n-1,r**i) | (1-r**n)/(1-r) | rewrite | n# r | 0 < r < 1
integral(l*exp(-l*x),x,0,t) | 1-exp(-l*t) | rewrite | l+ x t+
integral(x**2,x,0,1) | 1/3 | rewrite | x
integral(x*(1-x),x,0,1) | 1/6 | rewrite | x
(X@w-y)@(X@w-y) | w@transpose(X)@X@w-2*y@X@w+y@y | rewrite | X[n,m] w[m] y[n]
(X@w-y)@(X@w-y) | 2*transpose(X)@(X@w-y) | differentiate:w | X[n,m] w[m] y[n]
w@transpose(X)@X@w-2*y@X@w+y@y | 2*transpose(X)@X@w-2*transpose(X)@y | differentiate:w | X[n,m] w[m] y[n]
2*transpose(X)@X@w-2*transpose(X)@y | inv(transpose(X)@X)@transpose(X)@y | solve:w | X[n,m] w[m] y[n] | n > m
2*transpose(X)@(X@w-y)+2*lam*w | inv(transpose(X)@X+lam*eye(m))@transpose(X)@y | solve:w | X[n,m] w[m] y[n] lam+
dot(X@w-y,X@w-y)+lam*dot(w,w) | 2*transpose(X)@(X@w-y)+2*lam*w | differentiate:w | X[n,m] w[m] y[n] lam+
norm(u-v)**2 | dot(u,u)-2*dot(u,v)+dot(v,v) | rewrite | u[n] v[n]
norm(u) | u/norm(u) | differentiate:u | u[n]
a@w+b | a | differentiate:w | a[n] w[n] b
w@A@w | (A+transpose(A))@w | differentiate:w | A[n,n] w[n]
w@A@w | 2*A@w | differentiate:w | A[n,n]!sym w[n]
transpose(A@B) | transpose(B)@transpose(A) | rewrite | A[n,m] B[m,k]
inv(A@B) | inv(B)@inv(A) | rewrite | A[n,n]!spd B[n,n]!spd
inv(transpose(A)) | transpose(inv(A)) | rewrite | A[n,n]!spd
trace(A@B) | trace(B@A) | rewrite | A[n,m] B[m,n]
trace(A@B) | transpose(B) | differentiate:A | A[n,m] B[m,n]
trace(transpose(A)@A) | 2*A | differentiate:A | A[n,m]
trace(transpose(A)@A) | sum(i,1,n,sum(j,1,m,A[i,j]**2)) | rewrite | A[n,m]
log(det(S)) | inv(S) | differentiate:S | S[n,n]!spd
det(A@B) | det(A)*det(B) | rewrite | A[n,n] B[n,n]
u@A@v | outer(u,v) | differentiate:A | A[n,m] u[n] v[m]
u@A@v | trace(A@outer(v,u)) | rewrite | A[n,m] u[n] v[m]
(x-mu)@inv(S)@(x-mu) | -2*inv(S)@(x-mu) | differentiate:mu | x[n] mu[n] S[n,n]!spd
norm(Q@v)**2 | norm(v)**2 | rewrite | Q[n,n]!orth v[n]
transpose(Q)@Q | eye(n) | rewrite | Q[n,n]!orth
sum(i,1,n,u[i]*v[i]) | dot(u,v) | rewrite | u[n] v[n]
sum(i,1,n,(u[i]-c)**2) | -2*sum(i,1,n,u[i]-c) | differentiate:c | u[n] c
-2*sum(i,1,n,u[i]-c) | sum(i,1,n,u[i])/n | solve:c | u[n] c
sum(i,1,n,(u[i]-sum(j,1,n,u[j])/n)**2) | sum(i,1,n,u[i]**2)-sum(j,1,n,u[j])**2/n | rewrite | u[n]
log(sum(i,1,n,exp(z[i]))) | exp(z)/sum(i,1,n,exp(z[i])) | differentiate:z | z[n]
sum(i,1,n,sigmoid(z[i])) | sigmoid(z)*(ones(n)-sigmoid(z)) | differentiate:z | z[n]
(transpose(X)@X+lam*eye(m))@v | transpose(X)@(X@v)+lam*v | rewrite | X[n,m] v[m] lam+
"""


def _symbol(t: str) -> Symbol:
    kind = "real"
    if "!" in t:
        t, k = t.split("!")
        kind = {"spd": "posdef", "sym": "symmetric", "orth": "orthogonal"}[k]
    shape: list[str] = []
    if "[" in t:
        t, dims = t[:-1].split("[")
        shape = dims.split(",")
    if t[-1] in "+#":
        t, kind = t[:-1], {"+": "positive", "#": "integer"}[t[-1]]
    return Symbol(name=t, shape=shape, assumption=kind)


def load(raw: str = RAW) -> list[tuple[Step, list[Symbol], list[str]]]:
    out = []
    for line in raw.strip().splitlines():
        p = [x.strip() for x in line.split(" | ")]
        op, _, var = p[2].partition(":")
        s = Step(before=p[0], after=p[1], operation=op, variable=var or None, reason="textbook", added_by_us=False)
        out.append((s, [_symbol(t) for t in p[3].split()], [c.strip() for c in p[4].split(";")] if len(p) > 4 else []))
    return out
