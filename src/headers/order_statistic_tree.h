#ifndef ORDER_STATISTIC_TREE_H
#define ORDER_STATISTIC_TREE_H

#include <cstddef>
#include <stdexcept>
#include <vector>

template <typename T>
class OrderStatisticTree {
private:
    enum Color { RED, BLACK };

    struct Node {
        T value;
        Color color;
        Node* left;
        Node* right;
        Node* parent;
        size_t size;
        size_t count;

        Node(const T& val) : value(val), color(RED), left(nullptr), right(nullptr), parent(nullptr), size(1), count(1) {}
        Node() : value(T()), color(BLACK), left(nullptr), right(nullptr), parent(nullptr), size(0), count(0) {} // For NIL
    };

    Node* root;
    Node* nil;

    void update_size(Node* x) {
        if (x != nil) {
            x->size = x->left->size + x->right->size + x->count;
        }
    }

    void left_rotate(Node* x) {
        Node* y = x->right;
        x->right = y->left;
        if (y->left != nil) {
            y->left->parent = x;
        }
        y->parent = x->parent;
        if (x->parent == nil) {
            root = y;
        } else if (x == x->parent->left) {
            x->parent->left = y;
        } else {
            x->parent->right = y;
        }
        y->left = x;
        x->parent = y;

        y->size = x->size;
        update_size(x);
    }

    void right_rotate(Node* x) {
        Node* y = x->left;
        x->left = y->right;
        if (y->right != nil) {
            y->right->parent = x;
        }
        y->parent = x->parent;
        if (x->parent == nil) {
            root = y;
        } else if (x == x->parent->right) {
            x->parent->right = y;
        } else {
            x->parent->left = y;
        }
        y->right = x;
        x->parent = y;

        y->size = x->size;
        update_size(x);
    }

    void insert_fixup(Node* k) {
        while (k->parent->color == RED) {
            if (k->parent == k->parent->parent->left) {
                Node* u = k->parent->parent->right;
                if (u->color == RED) {
                    u->color = BLACK;
                    k->parent->color = BLACK;
                    k->parent->parent->color = RED;
                    k = k->parent->parent;
                } else {
                    if (k == k->parent->right) {
                        k = k->parent;
                        left_rotate(k);
                    }
                    k->parent->color = BLACK;
                    k->parent->parent->color = RED;
                    right_rotate(k->parent->parent);
                }
            } else {
                Node* u = k->parent->parent->left;
                if (u->color == RED) {
                    u->color = BLACK;
                    k->parent->color = BLACK;
                    k->parent->parent->color = RED;
                    k = k->parent->parent;
                } else {
                    if (k == k->parent->left) {
                        k = k->parent;
                        right_rotate(k);
                    }
                    k->parent->color = BLACK;
                    k->parent->parent->color = RED;
                    left_rotate(k->parent->parent);
                }
            }
        }
        root->color = BLACK;
    }

    void rb_transplant(Node* u, Node* v) {
        if (u->parent == nil) {
            root = v;
        } else if (u == u->parent->left) {
            u->parent->left = v;
        } else {
            u->parent->right = v;
        }
        v->parent = u->parent;
    }

    void delete_fixup(Node* x) {
        while (x != root && x->color == BLACK) {
            if (x == x->parent->left) {
                Node* w = x->parent->right;
                if (w->color == RED) {
                    w->color = BLACK;
                    x->parent->color = RED;
                    left_rotate(x->parent);
                    w = x->parent->right;
                }
                if (w->left->color == BLACK && w->right->color == BLACK) {
                    w->color = RED;
                    x = x->parent;
                } else {
                    if (w->right->color == BLACK) {
                        w->left->color = BLACK;
                        w->color = RED;
                        right_rotate(w);
                        w = x->parent->right;
                    }
                    w->color = x->parent->color;
                    x->parent->color = BLACK;
                    w->right->color = BLACK;
                    left_rotate(x->parent);
                    x = root;
                }
            } else {
                Node* w = x->parent->left;
                if (w->color == RED) {
                    w->color = BLACK;
                    x->parent->color = RED;
                    right_rotate(x->parent);
                    w = x->parent->left;
                }
                if (w->right->color == BLACK && w->left->color == BLACK) {
                    w->color = RED;
                    x = x->parent;
                } else {
                    if (w->left->color == BLACK) {
                        w->right->color = BLACK;
                        w->color = RED;
                        left_rotate(w);
                        w = x->parent->left;
                    }
                    w->color = x->parent->color;
                    x->parent->color = BLACK;
                    w->left->color = BLACK;
                    right_rotate(x->parent);
                    x = root;
                }
            }
        }
        x->color = BLACK;
    }

    Node* minimum(Node* node) const {
        while (node->left != nil) {
            node = node->left;
        }
        return node;
    }

    void destroy_tree(Node* node) {
        if (node != nil) {
            destroy_tree(node->left);
            destroy_tree(node->right);
            delete node;
        }
    }

    void inorder_helper(Node* node, std::vector<T>& result) const {
        if (node != nil) {
            inorder_helper(node->left, result);
            for (size_t i = 0; i < node->count; ++i) {
                result.push_back(node->value);
            }
            inorder_helper(node->right, result);
        }
    }

public:
    OrderStatisticTree() {
        nil = new Node();
        nil->color = BLACK;
        nil->size = 0;
        nil->count = 0;
        nil->left = nil;
        nil->right = nil;
        nil->parent = nil;
        root = nil;
    }

    ~OrderStatisticTree() {
        destroy_tree(root);
        delete nil;
    }

    OrderStatisticTree(const OrderStatisticTree&) = delete;
    OrderStatisticTree& operator=(const OrderStatisticTree&) = delete;

    void insert(const T& key) {
        Node* y = nil;
        Node* x = root;
        while (x != nil) {
            y = x;
            if (key < x->value) {
                x = x->left;
            } else if (key > x->value) {
                x = x->right;
            } else {
                x->count++;
                Node* cur = x;
                while (cur != nil) {
                    update_size(cur);
                    cur = cur->parent;
                }
                return;
            }
        }

        Node* node = new Node(key);
        node->parent = y;
        node->left = nil;
        node->right = nil;
        node->color = RED;
        node->size = 1;
        node->count = 1;

        if (y == nil) {
            root = node;
        } else if (key < y->value) {
            y->left = node;
        } else {
            y->right = node;
        }

        Node* cur = node;
        while (cur != nil) {
            update_size(cur);
            cur = cur->parent;
        }

        insert_fixup(node);
    }

    void erase(const T& data) {
        Node* z = root;
        while (z != nil) {
            if (data == z->value) break;
            else if (data < z->value) z = z->left;
            else z = z->right;
        }

        if (z == nil) return;

        if (z->count > 1) {
            z->count--;
            Node* cur = z;
            while (cur != nil) {
                update_size(cur);
                cur = cur->parent;
            }
            return;
        }

        Node* y = z;
        Color y_original_color = y->color;
        Node* x;
        Node* fix_size_from;

        if (z->left == nil) {
            x = z->right;
            fix_size_from = z->parent;
            rb_transplant(z, z->right);
        } else if (z->right == nil) {
            x = z->left;
            fix_size_from = z->parent;
            rb_transplant(z, z->left);
        } else {
            y = minimum(z->right);
            y_original_color = y->color;
            x = y->right;
            if (y->parent == z) {
                fix_size_from = y;
            } else {
                fix_size_from = y->parent;
                rb_transplant(y, y->right);
                y->right = z->right;
                y->right->parent = y;
            }
            rb_transplant(z, y);
            y->left = z->left;
            y->left->parent = y;
            y->color = z->color;
        }

        delete z;

        Node* cur = fix_size_from;
        while (cur != nil) {
            update_size(cur);
            cur = cur->parent;
        }

        // Only do fixup if tree logic was deeply affected by an actual black node deletion
        if (y_original_color == BLACK) {
            delete_fixup(x);
        }
    }

    // Returns a pointer to the k-th smallest element (0-based)
    const T* select(size_t k) const {
        if (k >= root->size) return nullptr;
        Node* x = root;
        while (x != nil) {
            size_t left_size = x->left->size;
            if (k >= left_size && k < left_size + x->count) {
                return &(x->value);
            } else if (k < left_size) {
                x = x->left;
            } else {
                k -= (left_size + x->count);
                x = x->right;
            }
        }
        return nullptr;
    }

    // Returns the starting rank (number of strictly smaller elements) of the key
    size_t rank(const T& key) const {
        size_t rank = 0;
        Node* x = root;
        while (x != nil) {
            if (key < x->value) {
                x = x->left;
            } else if (key > x->value) {
                rank += x->left->size + x->count;
                x = x->right;
            } else {
                rank += x->left->size;
                break;
            }
        }
        return rank;
    }

    bool contains(const T& key) const {
        Node* x = root;
        while (x != nil) {
            if (key < x->value) x = x->left;
            else if (key > x->value) x = x->right;
            else return true;
        }
        return false;
    }

    size_t size() const {
        return root->size;
    }

    bool empty() const {
        return root == nil;
    }

    void clear() {
        destroy_tree(root);
        root = nil;
    }

    std::vector<T> inorder() const {
        std::vector<T> result;
        inorder_helper(root, result);
        return result;
    }
};

#endif // ORDER_STATISTIC_TREE_H
