#include <cstdlib>
#include <iostream>
#include <string>

// Hand-reviewed synthetic coverage reference, not avionics production code.
bool decision(bool a, bool b, bool c) {
    return (a && b) || c;
}

int main(int argc, char **argv) {
    if (argc != 5) return 2;
    const bool value = decision(std::atoi(argv[2]), std::atoi(argv[3]), std::atoi(argv[4]));
    std::cout << "{\"result\":" << (value ? "true" : "false") << "}\n";
    return 0;
}
