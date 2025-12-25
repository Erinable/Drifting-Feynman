#include <iostream>
#include <vector>
#include <string>

int main() {
    std::vector<std::string> msg = {"Hello", "C++", "World", "from", "your", "Mac!"};

    for (const std::string& word : msg) {
        std::cout << word << " ";
    }
    std::cout << std::endl;

    return 0;
}
