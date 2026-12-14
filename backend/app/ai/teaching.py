"""Curated teaching material used by the deterministic tutor and as grounding for Gemini.
Each concept can provide an analogy (simpler explanation), a worked example and a trace."""

ANALOGIES = {
    "python.dicts": "Think of a dictionary like your phone's contact list: you look up a number by the person's *name* "
                    "(the key), not by scrolling to position 37. Each name appears once; asking for a name that is not "
                    "saved gives an error unless you say what to return instead (d.get(name, default)).",
    "python.recursion": "Recursion is like opening Russian nesting dolls: open one doll, find a smaller doll, repeat — and "
                        "you must stop at the smallest doll that does not open. That smallest doll is the base case.",
    "python.lists": "A list is like a numbered row of lockers starting at locker 0; you can add, remove or change what is "
                    "inside any locker.",
    "python.control-flow": "A loop is like a teacher calling the attendance list: the same action ('say present') for "
                           "every name, one at a time.",
    "python.functions": "A function is a recipe card: give it ingredients (arguments), it follows the steps and hands "
                        "back a dish (the return value).",
    "python.oop": "A class is a blueprint; each object is a house built from it. Every house has its own furniture "
                  "(attributes) but shares the same design for doors and windows (methods).",
    "python.errors": "try/except is a safety net under a trapeze: you catch the specific fall you expect, and let "
                     "everything else be noticed.",
    "javascript.arrays-objects": "An array is an ordered queue of values; an object is a labelled box where each label "
                                 "(key) points at a value.",
    "javascript.functions": "A closure is a backpack: a function carries the variables from where it was created and can "
                            "still use them later.",
    "javascript.async": "await is like a restaurant buzzer: you place the order (start the promise), and your code waits "
                        "for the buzz (resolution) before picking up the food.",
}

EXAMPLES = {
    "python.dicts": "counts = {}\nfor ch in 'abca':\n    counts[ch] = counts.get(ch, 0) + 1\nprint(counts)  # {'a': 2, 'b': 1, 'c': 1}",
    "python.recursion": "def countdown(n):\n    if n == 0:          # base case\n        print('Go!')\n        return\n    print(n)\n    countdown(n - 1)    # smaller problem",
    "python.lists": "nums = [3, 9, 2]\nbiggest = nums[0]\nfor x in nums[1:]:\n    if x > biggest:\n        biggest = x\nprint(biggest)",
    "python.control-flow": "for i in range(1, 4):\n    if i % 2 == 0:\n        print(i, 'even')\n    else:\n        print(i, 'odd')",
    "python.functions": "def area(w, h=1):\n    return w * h\n\nprint(area(3, 4))  # 12",
    "python.oop": "class Counter:\n    def __init__(self):\n        self.value = 0\n    def increment(self):\n        self.value += 1\n\nc = Counter(); c.increment(); print(c.value)",
    "python.errors": "try:\n    n = int(text)\nexcept ValueError:\n    print('not a number')",
    "javascript.arrays-objects": "const counts = {};\nfor (const w of ['a', 'b', 'a']) {\n  counts[w] = (counts[w] || 0) + 1;\n}\nconsole.log(counts); // { a: 2, b: 1 }",
    "javascript.functions": "function makeAdder(n) {\n  return (x) => x + n;\n}\nconst add2 = makeAdder(2);\nconsole.log(add2(5)); // 7",
}

TRACES = {
    "python.dicts": "Trace counts for 'aba':\n1. ch='a' → 'a' not in counts → get returns 0 → counts={'a':1}\n"
                    "2. ch='b' → counts={'a':1,'b':1}\n3. ch='a' → get returns 1 → counts={'a':2,'b':1}",
    "python.recursion": "Trace fact(3):\nfact(3) = 3 * fact(2)\n  fact(2) = 2 * fact(1)\n    fact(1) = 1   ← base case stops here\n"
                        "  fact(2) = 2 * 1 = 2\nfact(3) = 3 * 2 = 6",
}

ERROR_TIPS = {
    "KeyError": "you read a dictionary key that is not present. Check with `if key in d` or use `d.get(key, default)`.",
    "IndexError": "you indexed past the end of a list. Valid indexes are 0 to len(list) - 1.",
    "TypeError": "two values of incompatible types were combined, or a function got the wrong arguments. Print the types "
                 "with type(x) to check.",
    "NameError": "a name is used before it is defined. Check spelling and where the variable is created.",
    "RecursionError": "the recursion never reached a base case. Make sure every call moves toward the base case.",
    "ValueError": "a conversion like int(text) received text that is not a valid number.",
    "ZeroDivisionError": "a division by zero happened. Check the divisor before dividing.",
    "AttributeError": "the object does not have that attribute or method. Check its type and spelling.",
    "SyntaxError": "Python could not parse the code. Look at the line mentioned and the one before it (missing colon, "
                   "bracket or quote).",
    "IndentationError": "indentation is inconsistent. Use 4 spaces per level, never mix tabs and spaces.",
    "ReferenceError": "a variable is used before it is declared. Check spelling and scope.",
}


# Beginner terms the offline tutor can explain when a learner asks "what is ...". Keys are matched as whole words.
GLOSSARY = {
    "syntax": "Syntax is the set of spelling and grammar rules of a programming language: which words, symbols and "
              "order the compiler accepts. In Java, for example, every statement ends with `;`, blocks sit inside `{ }`, "
              "and a variable is declared as `type name = value;`. Code with a syntax mistake does not run at all; the "
              "compiler points at the line it could not understand.",
    "statically typed": "Statically typed means every variable's type is fixed when you write the code, and the compiler "
                        "checks it before the program runs. `int age = 21;` can only ever hold whole numbers; "
                        "`age = \"twenty\";` is rejected at compile time instead of failing later.",
    "type": "A type says what kind of value something is and what you can do with it: `int` (whole numbers), `double` "
            "(decimals), `boolean` (true/false), `char` (one character), `String` (text).",
    "variable": "A variable is a named box that holds a value. In Java you give its type when you create it: "
                "`int score = 10;` then you can change it: `score = 15;`.",
    "compiled": "Compiled means a tool (the compiler, `javac` for Java) reads your whole program first, checks it and "
                "translates it into a form the machine can run. Errors are found before the program starts.",
    "compiler": "The compiler checks your source code and translates it. For Java, `javac Main.java` produces "
                "`Main.class` (bytecode).",
    "bytecode": "Bytecode is what the Java compiler produces: instructions for the Java Virtual Machine rather than for "
                "one particular processor. That is why the same compiled Java runs on Windows, Linux and macOS.",
    "jvm": "The JVM (Java Virtual Machine) is the program that runs Java bytecode. You install it with a JDK or JRE; "
           "`java Main` starts the JVM and runs your class.",
    "jdk": "The JDK (Java Development Kit) contains the compiler `javac`, the JVM and the standard library. Install a "
           "JDK (17 or newer) to write and run Java on your computer.",
    "class": "A class is a blueprint that groups data (fields) and behaviour (methods). In Java all code lives inside a "
             "class, even a first program: `public class Main { ... }`.",
    "object": "An object is one thing built from a class with `new`: `Student s = new Student(\"Asha\", 72);`. Each "
              "object has its own copy of the fields.",
    "method": "A method is a named block of code inside a class that you can call. Its header says what it returns and "
              "what it takes: `static int square(int x) { return x * x; }`.",
    "function": "A function is a named, reusable block of code that takes inputs (parameters) and can return a result. "
                "In Java functions are called methods because they belong to a class.",
    "main": "`public static void main(String[] args)` is where a Java program starts. `public`: callable from outside; "
            "`static`: runs without creating an object; `void`: returns nothing; `String[] args`: command-line words.",
    "static": "`static` means the method or field belongs to the class itself, not to one object, so you can call it "
              "without `new`. That is why `main` and simple helper methods are static.",
    "public": "`public` is an access modifier: anyone can use the class or method. `private` means only code inside "
              "the same class can.",
    "private": "`private` hides a field or method so only the class's own code can use it. It protects the data from "
               "being set to bad values from outside.",
    "void": "`void` as a return type means the method does its job but returns no value.",
    "string": "A String is text in double quotes: `String name = \"Ravi\";`. Join with `+`; compare with `.equals`.",
    "array": "An array holds a fixed number of values of one type: `int[] nums = {3, 5, 7};`. Indexes start at 0 and "
             "`nums.length` is its size.",
    "loop": "A loop repeats code. `for (int i = 0; i < 3; i++) { ... }` runs three times; `while (cond) { ... }` runs "
            "as long as the condition is true.",
    "semicolon": "In Java a semicolon `;` ends each statement, like a full stop ends a sentence. Forgetting one is the "
                 "most common first syntax error.",
    "constructor": "A constructor runs when an object is created with `new`. It has the class's name and no return "
                   "type, and usually sets the fields: `Student(String name) { this.name = name; }`.",
    "interface": "An interface is a contract: a list of methods without bodies. A class that `implements` it must "
                 "provide them, so other code can use any such class the same way.",
    "inheritance": "Inheritance lets a class `extend` another and reuse its fields and methods, overriding the ones "
                   "that differ. Use it only for true is-a relationships (a Dog is an Animal).",
    "generic": "Generics put a type in angle brackets so a collection knows what it holds: `List<String>`. The compiler "
               "then stops you adding the wrong type.",
    "lambda": "A lambda is a small function written inline: `n -> n * 2` takes n and returns n * 2. Streams use them.",
    "parameter": "A parameter is an input a method declares, `int x` in `square(int x)`; the value you pass when "
                 "calling it, `square(5)`, is the argument.",
}


def _load_why_terms() -> dict[str, str]:
    import json
    from pathlib import Path
    return json.loads((Path(__file__).resolve().parent.parent / "data" / "why.json").read_text(encoding="utf-8"))["terms"]


# Why we use each glossary word (data/why.json, reviewed with the topic reasons)
WHY_TERMS = _load_why_terms()
