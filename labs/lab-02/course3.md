# Java Object-Oriented Programming

## Inheritance
Inheritance is a mechanism where a new class (subclass) derives properties and behaviors from an existing class (superclass). In Java, inheritance is implemented using the extends keyword. A subclass inherits all non-private methods and fields from its superclass. Java supports single inheritance, meaning a class can only extend one superclass.

## Polymorphism
Polymorphism allows objects of different classes to be treated as objects of a common superclass. There are two types: compile-time polymorphism (method overloading) and runtime polymorphism (method overriding). Method overriding occurs when a subclass provides a specific implementation of a method already defined in its superclass. The @Override annotation is used to indicate that a method is being overridden.

## Encapsulation
Encapsulation is the practice of hiding internal state and requiring all interaction to be performed through an object's methods. In Java, encapsulation is achieved by declaring class fields as private and providing public getter and setter methods. This protects the integrity of the data and makes code easier to maintain.

## Interfaces
An interface in Java is a reference type that contains abstract methods and constants. A class implements an interface using the implements keyword and must provide implementations for all abstract methods. Unlike inheritance, a class can implement multiple interfaces, which allows Java to achieve a form of multiple inheritance.

## Exception Handling
Exception handling in Java uses try, catch, and finally blocks. A try block contains code that might throw an exception. A catch block handles the exception. The finally block always executes regardless of whether an exception occurred. Checked exceptions must be declared in the method signature using the throws keyword, while unchecked exceptions extend RuntimeException.
